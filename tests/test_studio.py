"""Integration acceptance for v3, independent of private datasets and the shared service."""

import copy
import io
import json
import os
import shutil
import time
import zipfile

import numpy as np
import pandas as pd
import pytest

from noxprint import analyse, csv_input, intelligence as iq, workflow as wf, reports
from noxprint.exchange import snapshot


@pytest.fixture
def inbox(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "profile"))
    folder = tmp_path / "logs"
    folder.mkdir()
    shutil.copy(wf.DEMO / "Engine B.parquet", folder)
    return folder


def test_explanations_use_actual_peak_row_and_do_not_change_prediction(inbox):
    item = wf.scan(inbox)[0][0]
    x = pd.DataFrame(item["inputs"], columns=item["columns"])
    cls = analyse.load_model()[0]
    peak = x.iloc[np.argmax(np.array(item["chart"])[:, 1])]
    for name, delta in item["drivers"]:
        cols = iq.GROUPS[name]
        modified = peak.copy()
        modified[cols] = x.median()[cols]
        probs = cls.predict_proba(pd.DataFrame([peak, modified]))
        assert delta == pytest.approx(probs[1, 0] - probs[0, 0], abs=1e-6)
    assert max(abs(v) for name, v in item["drivers"]) > 0.1
    assert item["flags"] == "28 / 141"


def test_same_asset_common_bins_and_no_comparison_for_unrelated_engines(inbox):
    shutil.copy(wf.DEMO / "Engine A.parquet", inbox)
    a, b = wf.scan(inbox)[0]
    assert iq.compare(a, b) is None
    wf.identity(inbox, a, "Fixture", "2026-01-01", "")
    wf.identity(inbox, b, "Fixture", "2026-01-02", "Label used only for a linkage test")
    assert iq.compare(a, b)["seconds"] >= 300
    assert iq.compare(b, a) is None
    assert iq.compare(a, dict(b, bands={})) is None
    assert iq.compare(a, dict(b, asset="other")) is None
    assert wf.scan(inbox)[0][0]["asset"] == "Fixture"


def test_replay_only_uses_future_complete_windows(inbox):
    it = wf.scan(inbox)[0][0]
    assert iq.replay([it])[0] == 6
    baseline = analyse.analyse(pd.read_parquet(inbox / it["file"]), analyse.load_model())["normal_median"]
    for hour, lo, mid, hi, target, last in it["backtest"]:
        values = [y for x, y in it["ratio"] if 300 <= round((x - hour) * 3600) <= 1800]
        assert len(values) >= 20 and lo <= mid <= hi
        assert (np.exp(np.median(np.log(np.array(values) + 0.05))) - 0.05) / baseline == pytest.approx(target, abs=5e-6)


def test_extra_channels_and_saved_map(inbox):
    path = inbox / "trip.csv"
    table = pd.read_csv(wf.DEMO / "example.csv")
    table["boost_kpa"] = 150.0
    table.to_csv(path, index=False)
    mapping = csv_input.guess(list(table.columns))
    wf.setting(inbox, "mapping:trip.csv", mapping)
    item = next(x for x in wf.scan(inbox)[0] if x["file"] == path.name)
    assert item["signals"]["boost_kpa"]["median"] == 150
    assert "Saved mapping" in item["source"]
    assert "boost_kpa" not in item["columns"]
    assert wf.scan(inbox)[1]["reused"] == 2


def test_priority_evidence_stale_write_and_verification(inbox, tmp_path):
    it = wf.scan(inbox)[0][0]
    stale = copy.deepcopy(it)
    wf.identity(inbox, it, "F1", "2026-01-03", "Service note")
    with pytest.raises(ValueError, match="changed"):
        wf.review(inbox, stale, "Open", "A", "B", "Old identity")
    path = tmp_path / "evidence.txt"
    path.write_bytes(b"fixture")
    with pytest.raises(ValueError):
        wf.review(inbox, it, "Resolved", "A", "B", "Too early")
    wf.review(inbox, it, "Verification pending", "A", "B", "Check", "High", path)
    wf.review(inbox, it, "Resolved", "A", "C", "Verified", "High")
    wf.review(inbox, it, "Reopened", "A", "C", "Recheck")
    mark = it["history"][0]["hash"]
    saved = tmp_path / "copy.txt"
    wf.attachment(inbox, mark, saved)
    assert saved.read_bytes() == path.read_bytes()
    assert "evidence.txt" in reports.html(it)
    with pytest.raises(FileExistsError):
        wf.attachment(inbox, mark, saved)


def test_local_reports_and_explicit_publish(inbox, tmp_path):
    items, run = wf.scan(inbox)
    assert reports.publish(inbox, items, run) is None
    wf.setting(inbox, "export", dict(directory=str(tmp_path), de=True))
    dest = reports.publish(inbox, items, run)
    assert (dest / "complete.json").exists()
    assert "Prüfung" in next(dest.glob("*.html")).read_text(encoding="utf8")
    assert (dest / "fleet.xlsx").read_bytes().startswith(b"PK")
    wf.setting(inbox, "export", dict(directory=str(inbox), de=False))
    with pytest.raises(ValueError):
        reports.publish(inbox, items, run)


def test_snapshot_minimizes_data_and_excel_avoids_formula_execution(inbox):
    item = wf.scan(inbox)[0][0]
    wf.review(inbox, item, "Investigating", "=1+1", "R", "<b>Private note</b>")
    public = json.loads(snapshot(item))
    assert public["case_id"] == item["id"] and "history" not in public and "signals" not in public
    assert "&lt;b&gt;" in reports.html(item, True)
    with zipfile.ZipFile(io.BytesIO(reports.excel([item]))) as z:
        assert not z.testzip()
        assert b"<f>" not in z.read("xl/worksheets/sheet1.xml")


def test_studio_pages_playback_and_printing(inbox):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from noxprint.studio import QApplication, Studio, Identity

    app = QApplication.instance() or QApplication([])
    window = Studio(inbox)
    window.show()
    end = time.monotonic() + 90
    while window.worker:
        app.processEvents()
        time.sleep(0.01)
        assert time.monotonic() < end
    assert window.item["trip"] == "Engine B"
    window.resize(1040, 680)
    for p in range(9):
        window.go(p)
        app.processEvents()
        assert window.scroll.horizontalScrollBar().maximum() == 0, p
    window.inspect("sensor")
    app.processEvents()
    assert not window.atlas.grab().isNull()
    window.atlas.explode(10)
    window.timeline.setValue(3)
    window.advance()
    assert window.timeline.value() == 4
    assert window.score_trace.x0 == window.sensor_trace.x0
    dialog = Identity(window)
    assert dialog.day.date().isValid()
    window.toggle()
    assert window.dark
    for lang in (True, False):
        result = reports.pdf(window.item, lang)
        assert result.startswith(b"%PDF") and b"%%EOF" in result
    assert window.close()
