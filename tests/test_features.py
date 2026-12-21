import numpy as np
import pandas as pd

from noxprint import features


def trip(n=2400, seed=0):
    r = np.random.default_rng(seed)
    co2 = r.uniform(5, 25, n)
    ppm = np.round(r.uniform(5, 60, n))
    d = pd.DataFrame(
        {
            "nox_ppm": ppm,
            "co2_gs": co2,
            "co2_pct": r.uniform(4, 9, n),
            "exhaust_c": 300.0 + 10 * np.sin(np.arange(n) / 200),
            "cold": 0.0,
            "zero_check": 0.0,
            "regen": 0.0,
        }
    )
    d["nox_gs"] = ppm * d.co2_gs / (d.co2_pct * 1e4) * 46 / 44
    return d


def test_fault_sizes_are_physically_right():
    d = trip()
    extra = features.inject(d, "less NOx removed", 10, 4.0).nox_gs - d.nox_gs
    assert np.allclose(extra / d.co2_gs * 1000, 0.4)  # 10 points of 4 g/kg
    drift = features.inject(d, "sensor drift", 30, 4.0).nox_ppm - d.nox_ppm
    assert np.isclose(drift.iloc[1800], 15)  # half an hour at 30 ppm per hour
    stuck = features.inject(d, "sensor stuck", 0, 4.0, start=100)
    assert stuck.nox_ppm[100:].nunique() == 1 and stuck.nox_gs[:100].equals(d.nox_gs[:100])


def test_adding_a_zero_size_fault_leaves_no_trace():
    d = trip()
    for kind in ("less NOx removed", "sensor drift"):
        a, b = features.window_table(d), features.window_table(features.inject(d, kind, 0, 4.0))
        assert np.allclose(a, b)


def test_tiny_decimals_do_not_change_the_same_reading_feature():
    d = trip()
    tiny = features.inject(d, "sensor drift", 0.2, 4.0)
    assert np.allclose(features.window_table(d).same, features.window_table(tiny).same, atol=0.02)
