"""Faults that the first tests left out: larger, uneven, coming and going, two at once, hidden, repaired. The frozen model judges them.
Made after the sealed trips had been opened, so this is not a new test. Writes harder_faults.txt"""

import os
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

sys.path[:0] = ["src", "experiments"]
from noxprint import analyse, coldkey, features, method
from robustness import hold, shift, trips_by_truck

LOSS = "less NOx removed"


def uneven(d, points, ref):
    """The same average loss, but three times as strong in a 200 C exhaust as in a 400 C one, as in an aged catalyst."""
    shape = np.interp(d.exhaust_c, [200, 400], [1.5, 0.5])
    co2 = d.co2_gs.clip(lower=0).fillna(0)
    shape *= co2.sum() / max((shape * co2).sum(), 1e-9)
    return shift(d, points / 100 * ref / 1000 * (d.co2_pct.clip(lower=0.2) * 1e4) * 44 / 46 * shape)


def part(d, on, harmed):
    """`harmed` where `on`, the clean trip elsewhere."""
    return d.assign(**{c: np.where(on, harmed[c], d[c]) for c in ("nox_ppm", "nox_gs")})


def scale(d, k):
    return d.assign(nox_ppm=d.nox_ppm * k, nox_gs=d.nox_gs * k)


def cases(d, ref):
    g, s = np.random.default_rng(0), np.arange(len(d))
    put = lambda kind, size, t=d: features.inject(t, kind, size, ref)
    flat = float(d.nox_ppm.median())
    stuck = shift(d, flat + g.integers(-1, 2, len(d)) - d.nox_ppm)  # jumps between three values, 2 ppm apart
    yield "nothing added", d
    for k in (5, 10, 15, 20):
        yield f"loss of {k} points", put(LOSS, k)
    for k in (5, 10):
        yield f"loss of {k} points, strongest when cool", uneven(d, k, ref)
    yield "loss of 10 points, on and off every 10 min", part(d, s // 600 % 2 == 0, put(LOSS, 10))
    yield "loss of 10 points, 5 min in every 30", part(d, s % 1800 < 300, put(LOSS, 10))
    yield "sensor sinks by 10% an hour", scale(d, np.clip(1 - 0.1 * s / 3600, 0, 1))
    yield "dead sensor that flickers by 2 ppm", stuck
    yield "loss of 10 points and sensor reads 20% low", scale(put(LOSS, 10), 0.8)
    yield "loss of 10 points and sensor reads 50% low", scale(put(LOSS, 10), 0.5)
    yield "loss of 10 points and drift of 30 ppm an hour", put("sensor drift", 30, put(LOSS, 10))
    yield "loss of 10 points, then stuck sensor", put("sensor stuck", 0, put(LOSS, 10))
    yield "damp day: NOx 10% lower", scale(d, 0.9)
    yield "dry day: NOx 10% higher", scale(d, 1.1)
    yield "CO2 flow stuck at its median", d.assign(co2_gs=float(d.co2_gs.median()))
    yield "exhaust sensor stuck at 300 C", d.assign(exhaust_c=300.0)
    yield "values held for 5 s", hold(d, 5)


def one(job):
    truck, files = job
    d = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    model = analyse.load_model()
    (classifier, columns, limit), (ref, _) = model, coldkey.reference(d)
    w = features.window_table(d)
    half = len(w) // 2
    if analyse.frozen_at(d) is not None or half < method.MIN_WINDOWS or len(w) - half - 5 < method.MIN_WINDOWS:
        return []
    split, out = int(w.start_row.iloc[half + 5]), []
    first, rest = d.iloc[:split], d.iloc[split:].reset_index(drop=True)

    def judge(name, normal, later):
        now = features.window_table(later)
        if len(now) < method.MIN_WINDOWS:
            return out.append((truck, name, *[np.nan] * 8))
        p = classifier.predict_proba(pd.DataFrame(features.patterns(normal, now, ref), columns=features.NAMES)[columns])
        hit = 1 - p[:, 0] > limit
        kinds = p[hit][:, 1:].argmax(1) if hit.any() else np.array([])
        rise = method.own_score(normal.ratio, now.ratio)
        out.append(
            (
                truck,
                name,
                100 * hit.mean(),
                float(hit.any()),
                *[np.mean(kinds == k) if len(kinds) else np.nan for k in range(3)],
                100 * (rise < -np.log(1.5)).mean(),
                100 * (1 - p[:, 0] > 0.9).mean(),
                100 * (1 - p[:, 0] > 0.97).mean(),
            )
        )

    for name, later in cases(rest, ref):
        judge(name, w.iloc[:half], later)
    # A repair: the fault is in the first half and gone in the second.
    judge("repaired: 10 points lost, then healthy", features.window_table(features.inject(first, LOSS, 10, ref)), rest)
    return out


if __name__ == "__main__":
    with ProcessPoolExecutor(8) as pool:
        rows = sum(pool.map(one, trips_by_truck().items()), [])
    names = ["flagged", "any", "catalyst", "drift", "stuck", "better", "at 0.90", "at 0.97"]
    R = pd.DataFrame(rows, columns=["truck", "case", *names])
    R.round(2).to_csv("experiments/harder_faults.csv", index=False)
    T = R.groupby("case", sort=False)[names].mean()
    T["any"] *= 100
    T[["catalyst", "drift", "stuck"]] *= 100
    T = T.round(0).astype("Int64")
    T.columns = ["checks flagged %", "trucks with alarm %", "said catalyst %", "said drift %", "said stuck %",
                 "lasting drop to 2/3 %", "flagged at 0.90 %", "flagged at 0.97 %"]  # fmt: skip
    text = (
        f"The frozen model on {R.truck.nunique()} sealed trucks, with faults that the first tests left out. Mean of trucks.\n"
        "The trips had been opened before, so this is not a new test. The published limit is 0.936.\n\n" + T.to_string()
    )
    open("experiments/harder_faults.txt", "w", encoding="utf-8").write(text + "\n")
    print(text)
