"""Release checks with public samples only. Never touch a user's review history."""

import copy
import os
from pathlib import Path
import shutil
import sys
import time
from xml.etree import ElementTree

import numpy as np
import pandas as pd
import pytest

from noxprint import workflow as flow, analyse
from noxprint.handoff import handoff, plot

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "profile"))
    path = tmp_path / "Review inbox"
    path.mkdir()
    shutil.copy(flow.DEMO / "Engine B.parquet", path)
    return path


def test_mixed_folder_reports_import_failure_without_losing_valid_trips(folder):
    (folder / "invalid.csv").write_text("nothing\n1\n")
    items, run = flow.scan(folder)
    assert run["errors"] == 1 and run["files"] == 2 and run["reused"] == 0
    assert items[0]["flags"] == "28 / 141" and items[0]["forecast"] == "0.91× usual"
    assert items[1]["category"] == "Data issue" and not items[1]["chart"]
    assert "Import failed" in handoff(items[1])
    assert flow.command(["--scan", str(folder)]) == 2
    assert flow.scan(folder)[1]["reused"] == 1
    assert len(list(folder.iterdir())) == 2


def test_changed_content_resets_review_and_preserves_previous_history(folder):
    path = folder / "Engine B.parquet"
    item = flow.scan(folder)[0][0]
    old = copy.deepcopy(item)
    flow.review(folder, item, "Awaiting peer", "Test lead", "Reviewer", "Check load before confirming.")
    again, stats = flow.scan(folder)
    assert stats["reused"] == 1 and again[0] == item
    with pytest.raises(ValueError, match="changed"):
        flow.review(folder, old, "Reviewed", "Other", "Engineer", "Stale")
    shutil.copyfile(flow.DEMO / "Engine E.parquet", path)
    new = flow.scan(folder)[0][0]
    assert not new["history"] and new["category"] == "High NOx" and new["id"] != old["id"]
    assert new["forecast"] == "Unavailable" and not new["demo"]
    with pytest.raises(ValueError, match="changed"):
        flow.review(folder, item, "Reviewed", "Other", "Engineer", "Wrong version")
    with flow.database(folder) as db:
        assert flow.history(db, item["id"]) == item["history"]


def test_removed_files_and_empty_scan(folder):
    item = flow.scan(folder)[0][0]
    (folder / item["file"]).unlink()
    assert flow.command(["--scan", str(folder)]) == 1
    assert flow.command(["--scan", str(folder / "missing")]) == 1
    assert flow.command(["--scan"]) == 1
    with pytest.raises(ValueError):
        flow.review(folder, item, "Reviewed", "Test", "A", "Removed")


def test_short_is_not_negative(folder):
    short = pd.read_parquet(folder / "Engine B.parquet").iloc[:100]
    short.to_parquet(folder / "brief.parquet")
    item = flow.scan(folder)[0][1]
    assert item["category"] == "Data issue" and item["flags"] == "Unscored"
    assert not plot(item) and item["forecast"] == "Unavailable"


def test_self_contained_handoff_and_required_review_fields(folder):
    item = flow.scan(folder)[0][0]
    with pytest.raises(ValueError):
        flow.review(folder, item, "Reviewed", "  ", "A", "Test")
    flow.review(folder, item, "Awaiting peer", "B <group>", "A", "<script>test()</script>")
    page = handoff(item)
    assert "Awaiting peer" in page and "&lt;script&gt;" in page and "<script>" not in page
    assert str(folder) not in page and item["id"] in page and "DEMO" not in page
    assert "28 / 141" in page and "0.91×" in page and "0.936" in page
    svg = ElementTree.fromstring(plot(item))
    assert len(svg.findall("{*}circle")) == 141


def test_export_roundtrip_preserves_inference(folder, tmp_path):
    item = flow.scan(folder)[0][0]
    target = tmp_path / "features.csv"
    flow.export_features(item, target)
    with pytest.raises(FileExistsError):
        flow.export_features(item, target)
    data = pd.read_csv(target, float_precision="round_trip")
    classifier, columns, limit = analyse.load_model()
    assert data.columns.tolist() == ["end_h", *columns]
    h, s, flag = np.array(item["chart"]).T
    np.testing.assert_array_equal(data.end_h, h)
    scores = 1 - classifier.predict_proba(data[columns])[:, 0]
    np.testing.assert_allclose(scores, s, atol=1e-14)
    np.testing.assert_array_equal(scores > limit, flag)


def test_matlab_files_are_current(tmp_path):
    sys.path.insert(0, str(ROOT / "tools"))
    from export_classifier import examples, write_model

    model = analyse.load_model()
    path = tmp_path / "classifier.csv"
    write_model(model, path)
    assert path.read_bytes() == (ROOT / "matlab/classifier.csv").read_bytes()
    rows, clock, expected = examples(model)
    for name, values in [("test_inputs", np.column_stack([clock, rows])), ("test_expected", expected)]:
        saved = np.loadtxt(ROOT / "matlab" / (name + ".csv"), delimiter=",", skiprows=1)
        np.testing.assert_allclose(saved, values, atol=1e-10, rtol=1e-10)


def test_review_ui_filters_persists_and_reopens(folder):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from noxprint.workbench import QApplication, Workbench, Review

    app = QApplication.instance() or QApplication([])
    w = Workbench(folder)
    w.show()

    def wait():
        end = time.monotonic() + 35
        while w.worker:
            app.processEvents()
            time.sleep(0.01)
            assert time.monotonic() < end
        app.processEvents()

    wait()
    assert w.chart.renderer().isValid() and w.title.text() == "Less NOx removed"
    w.search.setText("absent")
    assert not w.visible and w.empty.isVisible()
    w.search.clear()
    dialog = Review(w, w.items[0])
    dialog.owner.setText("Calibration")
    dialog.reviewer.setText("R1")
    dialog.state.setCurrentText("Awaiting peer")
    dialog.note.setPlainText("Need matched load.")
    dialog.save()
    w.reload()
    wait()
    w.filter.setCurrentText("Awaiting peer")
    w.search.setText("calibr")
    assert len(w.visible) == 1 and "Need matched load." in w.review_text.text()
    w.filter.setCurrentText("Reviewed")
    assert not w.visible
    w.close()
