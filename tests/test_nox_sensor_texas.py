"""experiments/nox_sensor_texas.py: the smaller file must keep the same machines, and T4 must read the range correctly."""

import sys

import pandas as pd

sys.path.insert(0, "experiments")
import nox_sensor_texas as T  # noqa: E402


def test_slim_keeps_turbines_without_catalyst(tmp_path, monkeypatch):
    (tmp_path / "plants").mkdir()
    rows = [
        ("01", "Combustion turbine", "Pipeline Natural Gas", "Dry Low NOx Burners"),
        ("2", "Combined cycle", "Natural Gas", ""),
        ("3", "Combined cycle", "Natural Gas", "Selective Catalytic Reduction"),
        ("4", "Tangentially-fired", "Coal", ""),
    ]
    names = ["Unit ID", "Unit Type", "Primary Fuel Type", "NOx Controls"]
    pd.DataFrame(rows, columns=names).to_csv(tmp_path / "plants/hourly-2024-xx.csv", index=False)
    monkeypatch.setattr(T, "RAW", tmp_path)
    kept = pd.read_csv(tmp_path / f"plants/hourly-2024-{T.slim('xx')}.csv", dtype=str)
    assert kept["Unit ID"].tolist() == ["01", "2"]


def test_fourth_rule():
    line = "T1 error lower by 9.0% (95% range over plants {} to 21.3)  PASS"
    assert T.fourth([line.format("-0.8")]).endswith("FAIL")
    assert T.fourth([line.format("1.0")]).endswith("PASS")
