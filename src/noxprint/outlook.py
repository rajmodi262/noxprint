"""Clock-based forecast, fitted on 2016/2018 only. See experiments/forecast.py."""

import numpy as np

from . import method


WEIGHTS = (0.093979, -0.242097, 0.24152, -0.023627)  # last 10 windows, previous 30 windows, trend, own normal level
BAND = 0.705154  # 80% of the forecasts on held-out engine families were this close, in log units


def inputs(v, own):
    """Last log level and four covariates in the same order for fitting and serving."""
    x = np.arange(60) - 29.5
    last, before = np.median(v[-30:]), np.median(v[-60:-30])
    return last, (np.median(v[-10:]) - last, last - before, x @ v[-60:] / (x @ x) * 30, own - last)


def outlook(normal_ratio, now_ratio):
    """(low, middle, high) NOx per CO2 for the next half hour as a multiple of the usual level, or None if the trip is too short."""
    v = np.r_[method.log_ratio(normal_ratio)[-60:], method.log_ratio(now_ratio)]
    if len(v) < 60:
        return None
    last, terms = inputs(v[-60:], np.median(method.log_ratio(normal_ratio)))
    change = np.dot(WEIGHTS, terms)
    usual = max(float(np.median(normal_ratio)), 1e-6)
    return tuple(max(0.0, float(np.exp(last + change + k) - method.OFFSET)) / usual for k in (-BAND, 0, BAND))


def recent(starts, end):
    """Only use history from this half within 90 minutes and ending less than a minute ago."""
    if len(starts) < 60 or not 0 <= end - starts[-1] - method.WINDOW < method.STEP:
        return False
    tail = starts[-60:]
    return tail[-1] - tail[0] + method.WINDOW <= 90 * 60 and np.diff(tail).max() <= method.WINDOW


def forecast(normal, ratios, starts, end):
    return outlook(normal, ratios) if recent(starts, end) else None
