"""Window the test data and score each window against the truck's own normal level."""
import numpy as np
import pandas as pd

WINDOW, STEP, MIN_USABLE, OFFSET = 300, 60, 200, 0.05


def usable(d):
    """Rows that can be judged: no cold catalyst, analyser zero check or filter cleaning, and nothing missing."""
    complete = d[["nox_gs", "co2_gs", "exhaust_c"]].notna().all(axis=1)
    return (complete & (d.cold != 1) & (d.zero_check != 1) & (d.regen != 1)).to_numpy()


def windows(d, ok, width=WINDOW, step=STEP, need=MIN_USABLE):
    """One row per window with grams of NOx per kilogram of CO2. Running totals make this O(n), not O(n * width)."""
    total = lambda v: np.r_[0.0, np.cumsum(np.where(ok, np.nan_to_num(v), 0.0))]
    n, nox, co2 = total(np.ones(len(d))), total(d.nox_gs.to_numpy()), total(d.co2_gs.to_numpy())
    a = np.arange(0, max(len(d) - width + 1, 0), step)
    cut = lambda t: t[a + width] - t[a]
    w = pd.DataFrame({"start_row": a, "usable": cut(n), "nox_g": cut(nox), "co2_kg": cut(co2) / 1000})
    w = w[(w.usable >= need) & (w.co2_kg > 0.1)].reset_index(drop=True)
    w["ratio"] = (w.nox_g / w.co2_kg).clip(lower=0)
    return w


PERSIST = 30      # windows looked back over: about half an hour of usable driving
MIN_WINDOWS = 40  # fewer than this in either half means "Not enough data"


def log_ratio(ratio):
    """The log tames spikes; OFFSET keeps near-zero readings from dominating."""
    return np.log(np.asarray(ratio, float) + OFFSET)


def lasting(values, quantile, n=PERSIST):
    """Quantile of the last n windows, so a short spike cannot raise an alarm."""
    return np.quantile(np.lib.stride_tricks.sliding_window_view(values, n), quantile, axis=1)


def own_score(normal, ratio):
    """Lasting rise above the truck's own normal level. 0.69 means about twice its normal."""
    return lasting(log_ratio(ratio) - np.median(log_ratio(normal)), 0.5)


def fixed_score(ratio):
    """Strongest fixed-limit rival found on the 2018 set."""
    return lasting(log_ratio(ratio), 0.25)


def halves(ratio):
    """First half teaches the normal level. Five windows are skipped because neighbours overlap."""
    h = len(ratio) // 2
    return ratio[:h], ratio[h + 5:]


def flag_limit(scores_by_truck, rate=0.05):
    """Limit that flags `rate` of windows averaged over trucks, so long trips do not dominate."""
    v = np.concatenate(scores_by_truck)
    w = np.concatenate([np.full(len(s), 1 / len(s)) for s in scores_by_truck]) / len(scores_by_truck)
    order = np.argsort(-v)
    return float(v[order][min(np.searchsorted(np.cumsum(w[order]), rate), len(v) - 1)])
