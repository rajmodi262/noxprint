import numpy as np
import pandas as pd

from noxprint import method


def table(n, seed=0):
    r = np.random.default_rng(seed)
    d = pd.DataFrame({"nox_gs": r.random(n) / 100, "co2_gs": r.random(n) * 20, "exhaust_c": 300.0})
    for c in ("cold", "zero_check", "regen"):
        d[c] = (r.random(n) < 0.05).astype(float)
    d.loc[r.random(n) < 0.05, "nox_gs"] = np.nan
    return d


def test_fast_windows_equal_slow_windows():
    for seed in range(5):
        d = table(2000, seed)
        ok = method.usable(d)
        w = method.windows(d, ok)
        assert len(w) > 5
        for r in w.itertuples():
            q = d[r.start_row : r.start_row + method.WINDOW][ok[r.start_row : r.start_row + method.WINDOW]]
            assert np.isclose(r.ratio, q.nox_gs.sum() / (q.co2_gs.sum() / 1000)) and r.usable == len(q)


def test_short_or_unusable_trip_gives_no_windows():
    assert method.windows(table(100), method.usable(table(100))).empty
    d = table(1000)
    d["cold"] = 1.0
    assert method.windows(d, method.usable(d)).empty


def test_spike_is_ignored_but_lasting_rise_is_not():
    normal = np.full(60, 0.2)
    spike = normal.copy()
    spike[20:30] = 5
    assert method.own_score(normal, spike).max() == 0
    assert np.isclose(method.own_score(normal, normal * 3)[0], np.log(0.65 / 0.25))


def test_flag_limit_counts_trucks_equally():
    L = method.flag_limit([np.arange(1000.0), np.arange(10.0)], 0.05)
    assert abs(((np.arange(1000) > L).mean() + 0) / 2 - 0.05) < 0.002
