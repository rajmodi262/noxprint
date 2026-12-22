"""The table of engine results must say what the saved outputs say, fails included."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "experiments"))


def test_every_result_is_in_its_saved_output():
    for r in pd.read_csv(ROOT / "experiments/all_engines.csv").itertuples():
        assert r.proof in (ROOT / "experiments" / r.source).read_text(encoding="utf8"), r.engine


def test_recent_normal_sees_a_change_but_not_a_steady_gap():
    import numpy as np
    from ship_recent_normal import START, gaps

    rng = np.random.default_rng(0)
    heat, speed = rng.normal(400, 20, 120), rng.normal(700, 20, 120)
    g = np.tile([10.0, -10, 5, -5, 0, 0], (120, 1))  # cylinders differ, but always in the same way
    assert np.abs(gaps(g, heat, speed, 60, 5)[START:]).max() == 0
    g[110:, 2] += 25
    assert gaps(g, heat, speed, 60, 5)[110, 2] == 25


def test_each_marine_sign_rises_for_its_own_part():
    from marine_names import signs

    d = pd.DataFrame(
        {
            "Engine Speed": 300.0,
            "Charge Air Press.": 1.0,
            "Charge Air IC Air Temp. Out": 40.0,
            "Charge Air IC Air Temp. In": 120.0,
            "Charge Air IC Cooling Water Temp. In": 25.0,
            "Compressor Filter Loss": 100.0,
            "Turbine Back Pressure": 800.0,
            "Sea Cooling Water Press.": 0.7,
        },
        index=[0, 1, 2, 3, 4],
    )
    (
        d.loc[1, "Compressor Filter Loss"],
        d.loc[2, "Turbine Back Pressure"],
        d.loc[3, "Charge Air IC Air Temp. Out"],
        d.loc[4, "Sea Cooling Water Press."],
    ) = 200, 1100, 70, 0.5
    s = signs(d)
    assert (s.iloc[1:] - s.iloc[0]).idxmax(axis=1).tolist() == ["filter", "outlet", "cooler", "pump"]


def test_heat_map_shows_each_sign_under_its_own_name():
    t = pd.read_csv(ROOT / "powerbi/data/new_engine.csv")
    r = pd.read_csv(ROOT / "experiments/unseen_engine_result.csv")
    for shown, sign in (("Boost", "boost"), ("Power", "power"), ("Fuel use", "fuel per kWh")):
        assert abs(t[t.sign == shown].change_pct.mean() - r[sign].mean()) < 0.05


def test_sql_cleaning_agrees_with_the_experiment():
    t = pd.read_csv(ROOT / "powerbi/data/sql_steps.csv").set_index("data").loc["Ship main engine"]
    told = (ROOT / "experiments/ship_result.txt").read_text(encoding="utf8")
    assert told.startswith(f"{t.rows_in} rounds written down, {t.rows_out} usable")
    e = pd.read_csv(ROOT / "powerbi/data/engines.csv")
    assert (e.height.isna() == e.level.isna()).all() and (e.nox_result[e.level.isna()] == "Not measured").all()


def test_weak_cylinder_is_the_one_that_moved():
    from injector_test import drop

    normal = pd.DataFrame({1: 2.0, 2: -1.0, 3: -1.0, "torque": 4000.0}, index=range(20))  # cylinders differ, as always
    fault = normal.copy()
    fault[3] -= 6
    v, cylinder = drop(fault, [normal, normal])
    assert (round(v, 6), cylinder) == (-6, 3)


def test_shortlist_is_learned_without_the_load_that_is_named():
    from fault_shortlist import FAULTS, LOADS, shortlist

    rng = np.random.default_rng(0)
    data = {
        (load, k): np.eye(len(FAULTS))[i] * 9 + rng.normal(0, 0.1, len(FAULTS))
        for load in LOADS
        for i, k in enumerate(FAULTS)
    }
    assert shortlist(data, 25, "d3") == ["d3"]
    alike = {"d3", "d4", "d5", "d6"}
    data.update(
        {(load, k): np.eye(len(FAULTS))[2] * 9 + rng.normal(0, 0.1, len(FAULTS)) for load in LOADS for k in alike}
    )
    names = shortlist(data, 25, "d3")
    assert len(names) > 1 and set(names) <= alike  # faults that look the same are named together


def test_shown_shortlist_numbers_match_the_saved_table():
    from noxprint import ship

    t = pd.read_csv(ROOT / "experiments/fault_shortlist.csv")
    told = t[t.answer != "cannot tell"]
    assert len(t) == 40 and ship.DATA["tests"]["shortlist"] == [len(told), told.in_list.sum()]


def test_fleet_break_even_counts_every_repair_once():
    sys.path.insert(0, str(ROOT / "business"))
    from build_calculator import fleet

    rows = fleet()
    assert rows[1] == (0.05, 252, 24) and rows[-1] == (1, 5045, 142)


def test_the_report_shows_the_measured_numbers():
    rules = pd.read_csv(ROOT / "powerbi/data/rules.csv")
    assert (len(rules), rules.passed.sum()) == (29, 20)
    bench = pd.read_csv(ROOT / "powerbi/data/bench.csv").groupby("fault").alarm.agg(["sum", "count"])
    assert bench.loc["Air filter blocked"].tolist() == [1, 4] and bench["sum"].sum() == 10
    trucks = pd.read_csv(ROOT / "powerbi/data/trucks.csv")
    for share, found in (
        (5, 24),
        (20, 63),
        (50, 110),
    ):  # the slider takes the first trucks, the 3D trucks the same ones
        first = trucks.nsmallest(round(len(trucks) * share / 100), "place")
        assert first.repair.sum() == found and first.hundredth.max() == share
    log, gap = (pd.read_csv(ROOT / f"powerbi/data/{n}.csv") for n in ("ship_log", "ship_gap"))
    assert log["round"].nunique() == 7093 and len(log) == 6 * 7093
    middle = log.assign(year=log.month.str[:4].astype(int)).groupby(["year", "no"]).gap_c.median()
    assert (middle - gap.set_index(["year", "no"]).gap_c).abs().max() <= 0.5  # the page shows whole degrees
