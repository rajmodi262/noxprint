"""What the next half hour of driving may look like if nothing changes.

The forecast starts from the last half hour and adds a small learned change. The weights were chosen on the 2016 and 2018 recordings;
experiments/forecast.py shows how they compare with simpler forecasts on the 2019 and 2021 recordings."""

import numpy as np

from . import method
from .fast import rolling_median

WEIGHTS = (0.7187, -0.1431, 0.1804, 0.0053)  # last 10 minutes, the half hour before, trend, own normal level
BAND = 0.679  # 80% of the forecasts on held-out engine families were this close, in log units


def outlook(normal_ratio, now_ratio):
    """(low, middle, high) NOx per CO2 for the next half hour as a multiple of the usual level, or None if the trip is too short."""
    v = np.r_[method.log_ratio(normal_ratio)[-60:], method.log_ratio(now_ratio)]
    if len(v) < 60:
        return None
    smooth, x = rolling_median(v[-60:].tolist(), method.PERSIST), np.arange(60) - 29.5
    last, before, own = smooth[-1], smooth[0], np.median(method.log_ratio(normal_ratio))
    change = np.dot(WEIGHTS, (np.median(v[-10:]) - last, last - before, x @ v[-60:] / (x @ x) * 30, own - last))
    usual = max(float(np.median(normal_ratio)), 1e-6)
    return tuple(max(0.0, float(np.exp(last + change + k) - method.OFFSET)) / usual for k in (-BAND, 0, BAND))
