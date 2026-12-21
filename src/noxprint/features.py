"""Simulated faults and the half-hour pattern features used by the classifier."""
import warnings
import numpy as np
import pandas as pd
from . import method as M

CLASSES = ["healthy", "less NOx removed", "sensor drift", "sensor stuck"]
NAMES = (["lvl_med", "lvl_lo", "lvl_hi", "own_med", "own_lo", "own_hi", "own_z", "loss_med", "loss_lo", "floor", "floor_own", "floor_slope",
          "loss_slope", "same_max", "same_med", "follow", "spread_own", "exhaust", "exhaust_own", "load_own", "ref"])


def inject(d, kind, size, ref, start=0):
    """Return a copy with one simulated fault from row `start` on. `ref` = engine-out estimate, g NOx per kg CO2."""
    d = d.copy(); on = np.arange(len(d)) >= start
    per_ppm = d.co2_gs / (d.co2_pct.clip(lower=.2) * 1e4) * 46 / 44      # grams per second carried by 1 ppm of NOx
    nox = d.nox_ppm.to_numpy(float).copy()
    if kind == "less NOx removed":                                      # size = efficiency points lost
        nox = nox + on * size / 100 * ref / 1000 * (d.co2_pct.clip(lower=.2) * 1e4).to_numpy() * 44 / 46
    elif kind == "sensor drift":                                        # size = ppm gained per hour
        nox = nox + on * size * np.clip(np.arange(len(d)) - start, 0, None) / 3600
    elif kind == "sensor stuck":                                        # size is not used
        i = start + int(np.argmax(np.isfinite(nox[start:]))); nox[i:] = nox[i]
    d["nox_gs"] = d.nox_gs + (nox - d.nox_ppm) * per_ppm
    d["nox_ppm"] = nox
    return d


def window_table(d):
    """One row of plain measurements per usable five-minute window."""
    ok = M.usable(d) & d.nox_ppm.notna().to_numpy()
    w = M.windows(d, ok)
    if w.empty: return w
    idx = w.start_row.to_numpy()[:, None] + np.arange(M.WINDOW)
    take = lambda c: np.where(ok[idx], d[c].to_numpy(float)[idx], np.nan)
    # Whole ppm for every trip: otherwise the decimals added by a simulated fault give it away to the model.
    ppm, co2 = np.round(take("nox_ppm")), take("co2_gs")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        w["floor"] = np.nanpercentile(ppm, 10, axis=1)
        w["same"] = np.nanmean(np.where(np.isnan(ppm[:, 1:]) | np.isnan(ppm[:, :-1]), np.nan, np.diff(ppm, axis=1) == 0), axis=1)
        a, b = ppm - np.nanmean(ppm, 1, keepdims=True), co2 - np.nanmean(co2, 1, keepdims=True)
        w["follow"] = np.nan_to_num(np.nanmean(a * b, 1) / np.sqrt(np.nanmean(a * a, 1) * np.nanmean(b * b, 1) + 1e-12))
        w["spread"] = np.log(np.nanstd(ppm, axis=1) + 1)
        w["exhaust"], w["load"] = np.nanmean(take("exhaust_c"), 1), np.log(np.nanmean(co2, 1) + .1)
    return w


def patterns(normal, now, ref):
    """Features of every half hour (30 windows) in `now`, judged against the truck's own `normal` windows."""
    n = M.PERSIST
    R = lambda v: np.lib.stride_tricks.sliding_window_view(np.asarray(v, float), n)
    q = lambda v, p: np.quantile(R(v), p, axis=1)
    t = np.arange(n) - (n - 1) / 2
    slope = lambda v: R(v) @ t / (t @ t)
    med = lambda c: np.median(normal[c])
    lv, base = M.log_ratio(now.ratio), M.log_ratio(normal.ratio)
    own = lv - np.median(base); mad = max(1.4826 * np.median(abs(base - np.median(base))), .2)
    loss = (now.ratio.to_numpy() - med("ratio")) / ref * 100            # efficiency points lost against its own normal
    F = [q(lv, .5), q(lv, .25), q(lv, .75), q(own, .5), q(own, .25), q(own, .75), q(own, .5) / mad, q(loss, .5), q(loss, .25),
         q(now.floor, .5), q(now.floor, .5) - med("floor"), slope(now.floor), slope(loss), q(now.same, 1), q(now.same, .5), q(now.follow, .5),
         q(now.spread, .5) - med("spread"), q(now.exhaust, .5), q(now.exhaust, .5) - med("exhaust"), q(now.load, .5) - med("load"), np.full(len(lv) - n + 1, ref)]
    return np.column_stack(F)
