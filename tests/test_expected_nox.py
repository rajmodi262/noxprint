"""The parts of experiments/expected_nox.py that could quietly make the comparison unfair."""

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "experiments")
import expected_nox as E  # noqa: E402
from noxprint import analyse  # noqa: E402


def test_long_checks_follow_the_app():
    gaps = np.random.default_rng(0).choice([60, 60, 60, 60, 120, 400], 300)
    starts = np.cumsum(gaps)
    assert list(E.gate(starts, E.LONG)) == list(analyse.checks(starts)[0])
    assert len(E.gate(starts[:10], E.SHORT)) == 0


def test_rates_are_compared_at_the_same_false_flags():
    n = 1000
    score = np.arange(n) / n
    S = pd.DataFrame({"file": "a", "kind": ["healthy"] * n + ["less NOx removed"] * n, "size": [0.0] * n + [5.0] * n})
    S["same"], S["better"] = np.r_[score, score], np.r_[score, score + 0.5]
    assert abs(E.found_at(S, "same").loc[("less NOx removed", 5.0), "5%"] - 5) < 0.5
    assert abs(E.found_at(S, "better").loc[("less NOx removed", 5.0), "5%"] - 55) < 0.5


def test_conditions_never_look_ahead_or_at_nox():
    n = 1200
    columns = ["co2_gs", "exhaust_c", "power_kw", "boost_bar", "speed_kmh", "intake_c", "coolant_c", "nox_gs", "nox_ppm"]
    d = pd.DataFrame(np.random.default_rng(1).uniform(5, 9, (n, len(columns))), columns=columns)
    w = pd.DataFrame({"start_row": [0, 300]})
    before = E.conditions(d, w)
    d.loc[600:, "exhaust_c"] = 999
    d[["nox_gs", "nox_ppm"]] = 0
    pd.testing.assert_frame_equal(before, E.conditions(d, w))
