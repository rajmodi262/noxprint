"""Derived evidence. Keep exploration separate from the frozen model and its thresholds."""

import numpy as np
import pandas as pd

from . import features, method, outlook

CHANNELS = {
    "nox_ppm": "Tailpipe NOx · ppm",
    "exhaust_c": "Exhaust · °C",
    "co2_gs": "CO2 flow · g/s",
    "co2_pct": "CO2 · %",
    "dpf_kpa": "DPF differential · kPa",
    "egr_cmd_pct": "EGR target · %",
    "egr_actual_pct": "EGR actual · %",
    "def_gs": "DEF dosing · g/s",
    "boost_kpa": "Boost · kPa",
    "fuel_gs": "Fuel flow · g/s",
    "nox_in_ppm": "Upstream NOx · ppm",
    **{f"cylinder_{i}_c": f"Cylinder {i} · °C" for i in range(1, 7)},
}
GROUPS = {
    "NOx level": ["lvl_med", "lvl_lo", "lvl_hi"],
    "Relative change": ["own_med", "own_lo", "own_hi", "own_z"],
    "Estimated loss": ["loss_med", "loss_lo", "loss_slope"],
    "Sensor floor": ["floor", "floor_own", "floor_slope"],
    "Repeated values": ["same_max", "same_med", "spread_own"],
    "Operating conditions": ["exhaust", "exhaust_own", "load_own", "ref"],
}


def clean(v):
    return round(float(v), 6) if pd.notna(v) and np.isfinite(v) else None


def context(data, raw, model):
    n = len(data)
    usable = method.usable(data) & data.nox_ppm.notna().to_numpy()
    minute = np.arange(n) // 60
    signals = {}
    for key in CHANNELS:
        if key not in data:
            continue
        s = pd.to_numeric(data[key], errors="coerce").replace([np.inf, -np.inf], np.nan)
        if not s.count():
            continue
        grouped = s.groupby(minute)
        values = grouped.median().where(grouped.count() >= 30)
        signals[key] = dict(
            valid=int(s.count()),
            median=clean(s.median()),
            lo=clean(s.min()),
            hi=clean(s.max()),
            series=[clean(v) for v in values],
        )
    info = dict(
        rows=n,
        eligible=int(usable.sum()),
        signals=signals,
        peer_value=raw["peer"],
        cold=int((data.cold == 1).sum()),
        regen=int((data.regen == 1).sum()),
        zero=int((data.zero_check == 1).sum()),
        silent=clean(raw["silent_h"]),
        outside=raw.get("outside", []),
        bands={},
        drivers=[],
        ranking=[],
        backtest=[],
        origins=0,
        curve=[],
        forecast_values=None,
    )
    if raw["status"] == "short":
        return info
    # 25 C x 5 g/s strata. CO2 flow is a load proxy, not shaft power.
    warm = data.loc[usable & (data.co2_gs > 1) & data.exhaust_c.between(250, 400, inclusive="left")]
    for (t, f), part in warm.groupby([warm.exhaust_c // 25, warm.co2_gs // 5]):
        if len(part) >= 120:
            info["bands"][f"{int(t * 25)}:{int(f * 5)}"] = [
                len(part),
                clean(1000 * part.nox_gs.sum() / part.co2_gs.sum()),
            ]
    for t, b, a in zip(raw["temperature"], raw["before"], raw["after"]):
        if np.isfinite(a) or np.isfinite(b):
            info["curve"].append([float(t), clean(b), clean(a)])
    info.update(
        ref=clean(raw["reference"]),
        own_ref=raw["own_reference"],
        split=clean(raw["split_h"]),
        skipped=int(raw["skipped_checks"]),
        first=raw.get("first_h"),
        kind=raw.get("kind"),
        ratio=[[clean(h), clean(v)] for h, v in zip(raw["now_h"], raw["now_ratio"])],
    )
    X = raw["inputs"]
    i = int(np.argmax(raw["scores"]))
    # Counterfactual sensitivity at peak relative to this run's own feature medians.
    peak = X.iloc[i]
    modified = pd.DataFrame([peak.copy() for _ in GROUPS], columns=X.columns).reset_index(drop=True)
    center = X.median()
    for j, cols in enumerate(GROUPS.values()):
        modified.loc[j, cols] = center[cols]
    scores = 1 - model[0].predict_proba(modified)[:, 0]
    info["drivers"] = sorted(
        [[name, clean(raw["top"] - s)] for name, s in zip(GROUPS, scores)], key=lambda x: -abs(x[1])
    )
    info["peak_h"] = float(raw["flag_h"][i])
    if raw["flagged"].any():
        weight = raw["class_outputs"][raw["flagged"], 1:].sum(axis=0)
        info["ranking"] = sorted(
            [[name, clean(v / weight.sum())] for name, v in zip(features.CLASSES[1:], weight)], key=lambda x: -x[1]
        )
    # Forward-only targets start after the last complete input window.
    starts = np.rint((raw["now_h"] - raw["split_h"]) * 3600).astype(int) - method.WINDOW
    end = n - round(raw["split_h"] * 3600)
    baseline = max(raw["normal_median"], 1e-6)
    values = raw["now_ratio"]
    if raw["outlook"] is not None:
        info["forecast_values"] = [clean(x) for x in raw["outlook"]]
        info["persistence"] = clean((np.exp(np.median(method.log_ratio(values[-30:]))) - method.OFFSET) / baseline)
    for j in range(59, len(starts), 5):
        origin = starts[j] + method.WINDOW
        if origin + 1800 > end:
            break
        result = outlook.forecast(raw["normal_ratio"], values[: j + 1], starts[: j + 1], origin)
        if result is None:
            continue
        info["origins"] += 1
        future = values[(starts >= origin) & (starts + method.WINDOW <= origin + 1800)]
        if len(future) < 20:
            continue
        target = (np.exp(np.median(method.log_ratio(future))) - method.OFFSET) / baseline
        last = (np.exp(np.median(method.log_ratio(values[j - 29 : j + 1]))) - method.OFFSET) / baseline
        info["backtest"].append([clean(x) for x in (raw["now_h"][j], *result, target, last)])
    return info


def replay(items):
    rows = [r for item in items for r in item.get("backtest", [])]
    if not rows:
        return None
    _, lo, mid, hi, target, last = np.asarray(rows).T
    return (
        len(rows),
        float(np.mean(abs(target - mid))),
        float(np.mean(abs(target - last))),
        float(np.mean((lo <= target) & (target <= hi))),
    )


def compare(old, new):
    """Hold operating mix constant by weighting each common cell by the smaller duration."""
    shared = sorted(
        k
        for k in old.get("bands", {}).keys() & new.get("bands", {}).keys()
        if old["bands"][k][1] is not None and new["bands"][k][1] is not None
    )
    if not shared or old["id"] == new["id"] or not old.get("asset") or old["asset"] != new.get("asset"):
        return None
    if not old.get("date") or not new.get("date") or old["date"] >= new["date"]:
        return None
    rows = [[min(old["bands"][k][0], new["bands"][k][0]), old["bands"][k][1], new["bands"][k][1]] for k in shared]
    weights, a, b = np.array(rows).T
    if sum(weights) < 300:
        return None
    return dict(
        seconds=int(sum(weights)),
        cells=len(rows),
        before=float(np.average(a, weights=weights)),
        after=float(np.average(b, weights=weights)),
    )


def neighbours(item, items):
    """Nearest profiles by normalized median exhaust, tailpipe and load signals."""

    def vector(case):
        signals = case.get("signals", {})
        keys = ("exhaust_c", "co2_gs", "nox_ppm")
        if not case["chart"] or not all(k in signals for k in keys):
            return None
        return np.array([signals[k]["median"] for k in keys]) / [25, 5, 20]

    x = vector(item)
    if x is None:
        return []
    near = []
    for other in items:
        y = vector(other)
        if y is not None and other["id"] != item["id"]:
            near.append((float(np.linalg.norm(y - x)), other))
    return sorted(near, key=lambda n: n[0])[:3]
