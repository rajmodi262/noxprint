import numpy as np
import pytest

from noxprint import loader


def sheet(**change):
    names = ["Local_Time", *loader.NUMERIC, *loader.FLAGS]
    units = {"Local_Time": "hh:mm:ss.x", **{k: v[1] for k, v in loader.NUMERIC.items()}, **change}
    row = ["235959.0", *["50"] * len(loader.NUMERIC), *["N"] * len(loader.FLAGS)]
    return [names, names, [units.get(n, "") for n in names], row, ["000000.0", *row[1:]]]


def test_units_and_midnight():
    d = loader.parse_data_sheet(sheet())
    assert d.exhaust_c[0] == pytest.approx(10) and d.speed_kmh[0] == pytest.approx(80.4672)
    assert list(np.diff(d.time_s)) == [1]


def test_clock_without_leading_zero():
    assert list(loader.clock_to_seconds(["92559", "092600.5"])) == [33959, 33960.5]


def test_wrong_unit_and_missing_column_are_refused():
    with pytest.raises(loader.BadFile, match="expected 'mph'"):
        loader.parse_data_sheet(sheet(veh_speed="km/h"))
    bad = sheet()
    bad[0] = bad[1] = ["x" if c == "nox_conc" else c for c in bad[0]]
    with pytest.raises(loader.BadFile, match="nox_conc"):
        loader.parse_data_sheet(bad)


def test_damaged_file(tmp_path):
    p = tmp_path / "a.xlsx"
    p.write_bytes(b"not a workbook")
    with pytest.raises(loader.BadFile, match="damaged"):
        list(loader.read_workbook(p))


def test_runs_include_ends():
    assert loader.runs([1, 1, 0, 1, 1, 1], 2) == [(0, 2), (3, 6)]
    assert loader.runs([0, 0], 1) == [] and loader.runs([], 1) == []


def test_match_uses_each_event_once():
    assert loader.match_starts([10, 11], [10, 50]) == 1
    assert loader.match_starts([10], [10, 11]) == 1


def test_2016_layout_with_names_lower_down():
    a = sheet()
    names, desc, units, *data = a
    d = loader.parse_data_sheet([["TestEngineFamilyName=X"] + [""] * (len(names) - 1), units, desc, names, *data])
    assert len(d) == 2 and d.exhaust_c[0] == pytest.approx(10)
