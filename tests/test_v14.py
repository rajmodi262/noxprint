"""Regression tests for the 1.4 review fixes. No raw data, GUI, or server required."""

import json
import shutil
import sys

import numpy as np
import pandas as pd
import pytest

from noxprint import analyse, app, batch, outlook
from test_features import trip

ROOT = analyse.HOME
sys.path.insert(0, str(ROOT))
from experiments.forecast import target_mask  # noqa: E402
from powerbi.configure_files import configure  # noqa: E402


@pytest.fixture(scope="module")
def model():
    return analyse.load_model()


@pytest.mark.parametrize("n", range(84, 91))
def test_window_boundary(n, model):
    result = analyse.analyse(trip((n + 4) * 60), model)
    assert (result["status"] == "short") == (n < 89)
    if n < 89:
        assert result["needed"] == 89 and result["windows"] == n


def test_cold_reference_uses_only_earlier_data(model):
    d = trip(12000)
    d.loc[:239, "exhaust_c"] = 150
    d.loc[:239, "nox_gs"] = d.co2_gs[:240] * 0.002
    d.loc[11000:, "exhaust_c"] = 150
    for ratio in (0.003, 0.01):
        d.loc[11000:, "nox_gs"] = d.co2_gs[11000:] * ratio
        assert analyse.analyse(d, model)["reference"] == pytest.approx(2.0)


def test_starts_skip_gaps_and_never_exceed_span():
    a = np.arange(30) * 60
    ids, spans = analyse.checks(np.r_[a, a + 4000])
    assert ids.tolist() == [0, 30] and spans.tolist() == [2040, 2040]
    assert not len(analyse.checks(a * 2)[0])
    a[5:] += 240
    a[10:] += 240
    a[15:] += 180
    assert analyse.checks(a)[1].tolist() == [2700]
    a[20:] += 60
    assert not len(analyse.checks(a)[0])


def test_gap_detection_is_reported_and_not_counted_as_normal(model):
    d = trip(18000)
    d.loc[11000:12000, "cold"] = 1
    r = analyse.analyse(d, model, "sensor stuck")
    assert r["skipped_checks"] > 0
    assert r["flagged"].all() and r["share"] == 1
    assert np.allclose((r["flag_h"] - r["check_start_h"]) * 60, r["span_min"])
    assert "First alert covers" in batch.timing(r)


def test_forward_clock_jump_becomes_blank_rows(model):
    d = trip(18000)
    d["time_s"] = np.arange(len(d)) + 50000.0
    assert analyse.fill_clock(d) is d
    gap = d.drop(index=range(4000, 4600)).reset_index(drop=True)
    gap.loc[4000:, "time_s"] += 0.3  # real files jump by parts of a second, too
    full = analyse.fill_clock(gap)
    assert len(full) == len(d) and list(np.diff(full.time_s)) == [1] * (len(d) - 1)
    assert full.nox_ppm[4000:4599].isna().all() and full.nox_ppm[4600] == d.nox_ppm[4600]
    blank = d.copy()
    blank.loc[4000:4599, blank.columns.drop("time_s")] = np.nan
    a, b = analyse.analyse(gap, model), analyse.analyse(blank, model)
    assert a["status"] != "short"
    assert np.array_equal(a["scores"], b["scores"]) and np.array_equal(a["flag_h"], b["flag_h"])


@pytest.mark.parametrize("fault", ["backwards", "repeated", "every second row", "missing", "days"])
def test_unusable_clock_is_refused(model, fault):
    d = trip(10000)
    t = np.arange(len(d), dtype=float)
    if fault == "every second row":
        t *= 2
    elif fault == "missing":
        t[4000] = np.nan
    else:
        t[4000:] += {"backwards": -15, "repeated": -1, "days": 3 * 86400}[fault]
    d["time_s"] = t
    r = analyse.analyse(d, model)
    assert r["status"] == "short" and r["windows"] == 0
    assert ("hours" if fault == "days" else "timestamps") in r["why_short"]


def test_forecast_target_never_overlaps_history():
    t = np.arange(0, 12000, 60)
    future = t[target_mask(t, 6000)]
    assert len(future) == 26
    assert future[0] == 6000 and future[-1] + 300 == 7800


def test_stale_or_disconnected_forecast_is_withheld():
    t = np.arange(60) * 60
    assert outlook.recent(t, 3840)
    assert not outlook.recent(t, 3900)
    assert not outlook.recent(t[1:], 3840)
    t[30:] += 600
    assert not outlook.recent(t, 4440)


def test_published_forecast_parameters_match_code():
    text = (ROOT / "experiments/forecast_v14.txt").read_text()
    assert str(list(outlook.WEIGHTS)) in text and str(outlook.BAND) in text
    matlab = (ROOT / "matlab/nox_outlook.m").read_text(encoding="utf8")
    assert all(str(v) in matlab for v in (*outlook.WEIGHTS, outlook.BAND))


@pytest.mark.parametrize("mode", ["same", "alias", "folder", "unrelated"])
def test_cli_preserves_inputs(tmp_path, monkeypatch, mode):
    f = tmp_path / "trip.csv"
    f.write_text("original")
    out = tmp_path / "out.csv"
    if mode == "alias":
        out.hardlink_to(f)
    elif mode == "unrelated":
        out.write_text("original")
    else:
        out = f
    src = tmp_path if mode == "folder" else f
    monkeypatch.setattr(sys, "argv", ["NOxPrint", "--check", str(src), "--out", str(out)])
    with pytest.raises(SystemExit, match="output|CSV name"):
        app.main()
    assert f.read_text() == out.read_text() == "original"
    assert not (tmp_path / "NOxPrint log.txt").exists()


def test_custom_output_does_not_become_input(tmp_path, monkeypatch):
    shutil.copy(ROOT / "samples/example.csv", tmp_path)
    out = tmp_path / "summary.csv"
    monkeypatch.setattr(sys, "argv", ["NOxPrint", "--check", str(tmp_path), "--out", str(out)])
    for _ in range(2):
        app.main()
        table = pd.read_csv(out, **batch.excel_style())
        assert table.File.tolist() == ["example.csv"]
        assert "CSV estimates" in table.Note[0]
    assert len((tmp_path / "NOxPrint log.txt").read_text().splitlines()) == 3


def test_interrupted_export_preserves_last_good_table(tmp_path, monkeypatch):
    table = pd.DataFrame(columns=batch.COLUMNS)
    out = tmp_path / "last.csv"
    batch.save(table, out)
    saved = out.read_bytes()

    def interrupt(path, **kwargs):
        path.write_text("incomplete")
        raise OSError("interrupted")

    monkeypatch.setattr(table, "to_csv", interrupt)
    with pytest.raises(OSError, match="interrupted"):
        batch.save(table, out)
    assert out.read_bytes() == saved and list(tmp_path.iterdir()) == [out]


def test_workbook_import_needs_no_cache(monkeypatch, tmp_path):
    from noxprint import loader

    def fake(path):
        yield "Sample", "Truck", trip(100), []

    monkeypatch.setattr(loader, "read_workbook", fake)
    name, data, note = next(batch.trips(tmp_path / "example.xlsx"))
    assert name == "Sample" and len(data) == 100 and "EPA" in note
    assert not list(tmp_path.iterdir())


def test_moved_powerbi_project_needs_no_database(tmp_path):
    (tmp_path / "NOxPrint.SemanticModel/definition").mkdir(parents=True)
    (tmp_path / "data").mkdir()
    (tmp_path / "data/engines.csv").touch()
    shutil.copy(ROOT / "powerbi/expressions.template", tmp_path)
    cfg = configure(tmp_path)
    assert str((tmp_path / "data").resolve()) in cfg.read_text(encoding="utf-8")
    assert configure(tmp_path) == cfg


def test_dashboard_exports_and_pages():
    reports = ROOT / "powerbi"
    for name, count in [("NOxPrint dashboard", 8), ("NOxPrint", 17)]:
        pages = list((reports / f"{name}.Report/definition/pages").glob("*/page.json"))
        assert len(pages) == count
        for page in pages:
            assert json.loads(page.read_text(encoding="utf-8-sig"))["name"] == page.parent.name
    for f in (reports / "NOxPrint.SemanticModel/definition/tables").glob("*.tmdl"):
        if "PostgreSQL.Database" in f.read_text(encoding="utf-8-sig"):
            assert (reports / "data" / (f.stem + ".csv")).is_file()
