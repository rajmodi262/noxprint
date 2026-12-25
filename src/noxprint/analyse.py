"""Turn one recorded trip into a finding, with the evidence behind it."""

import hashlib
import json
import os
import sys
from pathlib import Path

os.environ.setdefault(
    "LOKY_MAX_CPU_COUNT", "1"
)  # joblib otherwise asks Windows for a tool that Windows 11 no longer has
import joblib
import numpy as np
import pandas as pd
import sklearn.ensemble  # noqa: F401  the saved model needs it, and the packager cannot see inside the model file
from . import coldkey, features, method
from .csv_input import MAX_HOURS
from .outlook import forecast

HOME = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
ADVICE = {
    "less NOx removed": "A different route or load can also cause this. Check DEF quality and dosing first, then the catalyst and exhaust leaks.",
    "sensor drift": "Check the NOx sensor against a reference before changing any catalyst part.",
    "sensor stuck": "Check the NOx sensor, its wiring and its connector.",
}


def wake_up_curve(d, ref, edges=np.arange(75, 426, 25)):
    """Estimated efficiency by exhaust temperature: the catalyst 'waking up' as it warms. Returns (temperature, percent)."""
    return (edges[:-1] + edges[1:]) / 2, np.array(
        [100 * (1 - coldkey.ratio_between(d, a, b, 60) / ref) for a, b in zip(edges[:-1], edges[1:])]
    )


LIMITS_MARK = "1e45fba05e90b663"  # start of the SHA-256 of models/frozen.json


def load_model():
    limits, file = HOME / "models/frozen.json", HOME / "models/noxprint.joblib"
    meta, mark = json.loads(limits.read_text()), lambda p: hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    if mark(file) != meta["sha256"]["models/noxprint.joblib"] or mark(limits) != LIMITS_MARK:
        # a changed model file could also run code, and a changed limit would not belong to the published results
        raise RuntimeError("The model or its limits are not the tested ones. Copy the NOxPrint folder again.")
    return joblib.load(file), meta["columns"], meta["limits"]["ML"]


# From experiments/peer_limit.json and recall_result.txt
PEER_LIMIT, PEERS, ABOVE_RECALLED, ABOVE_OTHERS = 0.5942, 146, 57, 2
# Middle values of the 73 training trucks, with 1.5 times more room on both sides: experiments/training_range.txt
TRAINED = {"NOx per CO2": (0, 5), "exhaust temperature": (100, 790), "CO2 flow": (1.26, 52)}
SURE = 0.75  # below this share of the alarms a second pattern is named, too: experiments/second_pattern.py


def peer_level(d):
    """Grams of NOx per kilogram of CO2 while the exhaust is at 250 to 300 C, or None. At one temperature, engines can be compared with each other."""
    v = coldkey.ratio_between(d, 250, 300)
    return None if np.isnan(v) else float(v)


# column: (name, unit, smallest change that a working sensor shows). Of 280 public recordings, one has a dead NOx reading and
# eight a dead exhaust temperature. All others move at least ten times as much: experiments/weather.txt.
CHANNELS = {
    "nox_ppm": ("NOx reading", "ppm", 5),
    "exhaust_c": ("exhaust temperature", "°C", 5),
    "co2_gs": ("CO2 flow", "g/s", 1),
}


def frozen_at(trip):
    """(name, value with unit) of a sensor that hardly moves in the whole recording, or None. A fault from the first second
    leaves no change to find."""
    for column, (name, unit, least) in CHANNELS.items():
        x = trip[column].dropna()
        if len(x) > 600 and x.max() - x.min() < least:
            return name, f"{x.median():.0f} {unit}"


def outside(trip, windows):
    """Where this engine lies outside the 73 training trucks, in words. The model was never tried there."""
    found = {
        "NOx per CO2": windows.ratio.median(),
        "exhaust temperature": trip.exhaust_c[trip.co2_gs > 1].median(),
        "CO2 flow": trip.co2_gs[trip.co2_gs > 1].median(),
    }
    return [k for k, v in found.items() if not TRAINED[k][0] <= v <= TRAINED[k][1]]


# The last 40 windows must remain after floor(n / 2) baseline windows and five skipped windows.
SKIP = 5
MIN_TOTAL = 2 * (method.MIN_WINDOWS + SKIP) - 1
MAX_SPAN = 45 * 60
MAX_STEP = 5 * 60


def checks(starts):
    """Indices of 30-window groups with bounded elapsed time and no uncovered gap."""
    groups = np.lib.stride_tricks.sliding_window_view(starts, method.PERSIST)
    spans = groups[:, -1] - groups[:, 0] + method.WINDOW
    keep = (spans <= MAX_SPAN) & (np.diff(groups, axis=1).max(axis=1) <= MAX_STEP)
    return np.flatnonzero(keep), spans[keep]


BAD_CLOCK = "The clock runs backwards or does not show one row per second. Check the timestamps."


def fill_clock(trip):
    """One row per second. Where the clock jumps forward the missing seconds become blank rows, as in the CSV import."""
    if "time_s" not in trip or not len(trip):
        return trip
    t = trip.time_s.to_numpy(dtype=float)
    if not np.isfinite(t).all():
        raise ValueError(BAD_CLOCK)
    if np.allclose(t - t[0], np.arange(len(t)), rtol=0, atol=0.5):
        return trip
    second = np.floor(t - t[0] + 0.5)
    step = np.diff(second)
    if (step < 1).any() or np.median(step) > 1:
        raise ValueError(BAD_CLOCK)
    if second[-1] > MAX_HOURS * 3600:
        raise ValueError(f"This recording covers more than {MAX_HOURS} hours. Split it into single trips.")
    full = trip.set_index(second).reindex(np.arange(second[-1] + 1))
    full["time_s"] = t[0] + full.index
    return full.reset_index(drop=True)


def short(trip, windows, silent, reason=None):
    """A trip that cannot be judged, with the most likely reason."""
    still, part = frozen_at(trip), lambda rows: f"{100 * rows.mean():.0f}% of the recording"
    why = (
        f"The {still[0]} stays at about {still[1]} for the whole recording. A working sensor never does that. Check the sensor and its wiring."
        if still is not None
        else f"There is no CO2 flow in {part(trip.co2_gs.fillna(0) <= 0)}. Check that column."
        if (trip.co2_gs.fillna(0) <= 0).mean() > 0.5
        else f"NOx readings are missing in {part(trip.nox_ppm.isna())}. Each five-minute window needs 200 of 300."
        if trip.nox_ppm.isna().mean() > 0.3
        else f"The catalyst was cold in {part(trip.cold == 1)}, and cold driving is not judged."
        if (trip.cold == 1).mean() > 0.4
        else "Record a longer warm drive."
    )
    return {
        "status": "short",
        "still": still,
        "why_short": reason or why,
        "peer": None if still is not None else peer_level(trip),
        "silent_h": silent,
        "windows": windows,
        "needed": MIN_TOTAL,
    }


def analyse(trip, model, fault="healthy", size=0.0, start_min=0, *, include_features=False):
    """First half of the trip teaches what is normal, second half is judged. A fault, if asked for, is simulated there,
    `start_min` minutes after the second half begins."""
    classifier, columns, limit = model
    try:
        trip = fill_clock(trip)
    except ValueError as error:
        return {**short(trip, 0, 0, str(error)), "peer": None}
    seen = np.flatnonzero(trip.nox_ppm.notna())
    silent = (len(trip) - 1 - (seen[-1] if len(seen) else -1)) / 3600  # hours without any reading at the end
    windows = features.window_table(trip)
    half = len(windows) // 2
    if frozen_at(trip) is not None or len(windows) < MIN_TOTAL:
        return short(trip, len(windows), silent)
    normal, split = windows.iloc[:half], int(windows.start_row.iloc[half + SKIP])
    ref, own_ref = coldkey.reference(trip.iloc[:split])
    last_start = max(0, (len(trip) - split) // 60 - 60)  # leaves at least an hour in which the fault can be seen
    start = split + 60 * max(0, min(start_min, last_start))
    later = features.inject(trip.iloc[split:].reset_index(drop=True), fault, size, ref, start - split)
    now = features.window_table(later)
    if len(now) < method.MIN_WINDOWS:
        return short(trip, half + SKIP + len(now), silent, "Too few usable windows after the split.")
    starts = now.start_row.to_numpy()
    valid, durations = checks(starts)
    if not len(valid):
        return short(
            trip,
            len(windows),
            silent,
            "Gaps prevent a 30-window check within 45 minutes. Record a continuous warm drive.",
        )
    patterns = features.patterns(normal, now, ref)
    inputs = pd.DataFrame(patterns[valid], columns=features.NAMES)[columns]
    chances = classifier.predict_proba(inputs)
    flagged = 1 - chances[:, 0] > limit

    def hours(rows):
        return rows / 3600

    carried = trip.nox_gs.where(trip.zero_check != 1).clip(lower=0).sum()
    out = {
        "nox_g": float(carried),
        "top": float((1 - chances[:, 0]).max()),
        "outside": outside(trip, windows),
        "lower": float(now.ratio.median() / max(normal.ratio.median(), 1e-6)),
        "status": "pattern" if flagged.any() else "none",
        "peer": peer_level(trip),
        "silent_h": silent,
        "reference": ref,
        "own_reference": own_ref,
        "split_h": hours(split),
        "normal_h": hours(normal.start_row.to_numpy() + method.WINDOW),
        "normal_ratio": normal.ratio.to_numpy(),
        "now_h": hours(split + now.start_row.to_numpy() + method.WINDOW),
        "now_ratio": now.ratio.to_numpy(),
        "scores": 1 - chances[:, 0],
        "flagged": flagged,
        "flag_h": hours(split + starts[valid + method.PERSIST - 1] + method.WINDOW),
        "check_start_h": hours(split + starts[valid]),
        "span_min": durations / 60,
        "skipped_checks": len(patterns) - len(valid),
        "normal_median": float(normal.ratio.median()),
        "simulated": fault != "healthy",
        "fault_h": hours(start),
        "last_start_min": last_start,
        "outlook": forecast(normal.ratio.to_numpy(), now.ratio.to_numpy(), starts, len(later)),
    }
    if include_features:
        out["inputs"] = inputs
        out["class_outputs"] = chances
    # Both curves use the same reference, so a gap between them is a change at the tailpipe.
    out["temperature"], out["before"] = wake_up_curve(trip.iloc[:split], ref)
    _, out["after"] = wake_up_curve(
        later.iloc[start - split :], ref
    )  # only driving with the fault, if one is simulated
    if flagged.any():
        share = chances[flagged][:, 1:].sum(axis=0)
        second, first = np.argsort(share)[-2:]
        kind = features.CLASSES[1 + first]
        out["second"] = features.CLASSES[1 + second] if share[first] < SURE * share.sum() else None
        out.update(
            kind=kind, advice=ADVICE[kind], first_h=float(out["flag_h"][flagged][0]), share=float(flagged.mean())
        )
        after = out["flag_h"][flagged & (out["flag_h"] >= out["fault_h"])]
        out["after_fault_h"] = float(after[0]) if len(after) else None
        behind = np.unique(valid[flagged, None] + np.arange(method.PERSIST))  # every window behind an alarm
        seen = now.iloc[behind]
        out["why"] = (
            f"Behind the alarms: NOx per CO2 was typically {seen.ratio.median() / max(out['normal_median'], 1e-6):.1f} times usual, and "
            f"{100 * seen.same.median():.0f}% of readings repeated the one before ({100 * normal.same.median():.0f}% in the first half)."
        )
        if kind == "sensor stuck" and seen.floor.median() < 2:  # seen on a 2016 truck with nothing added
            out["doubt"] = "The readings are close to 0 ppm. A very clean engine can look like this, too."
            out["why"] += " " + out["doubt"]
    return out
