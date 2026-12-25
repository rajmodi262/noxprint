"""experiments/nox_sensor.py: no estimate may use a NOx reading from the last 24 running hours or from the future."""

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "experiments")
from nox_sensor import BREAK, FIRST, INPUTS, recent, sensor  # noqa: E402


def machine(n=1400):
    rng = np.random.default_rng(0)
    d = pd.DataFrame(rng.random((n, len(INPUTS))), columns=INPUTS)
    y = -3 + d.load + 0.1 * rng.normal(size=n)
    return d.assign(y=y, nox=np.exp(y), plant=1, unit="1/1", time=pd.date_range("2024", periods=n, freq="h"))


def test_newer_readings_change_nothing():
    d, row = machine(), 1100
    changed = d.copy()
    changed.loc[row - BREAK + 1 :, "y"] += 5
    changed["nox"] = np.exp(changed.y)
    a, b = (sensor(x).iloc[: row - FIRST + 1][["own", "model", "sensor", "trust", "wide"]] for x in (d, changed))
    pd.testing.assert_frame_equal(a, b)


def test_model_is_trusted_where_it_helps():
    out = sensor(machine())
    assert out.trust.iloc[-1] == 1
    assert (out.sensor - np.log(out.nox)).abs().mean() < 0.6 * (out.own - np.log(out.nox)).abs().mean()


def test_recent_level_is_a_day_old():
    assert np.isnan(recent(np.arange(48.0))[46]) and recent(np.arange(48.0))[47] == 11.5
