"""Fit a clock-based 30-minute forecast and evaluate it on previously studied recordings.

Run from the repository root. The v1.3 protocol and output are in forecast_v13.py and forecast.txt.
"""

from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from noxprint import analyse, coldkey, features, method, outlook  # noqa: E402

CASES = [("healthy", 0), ("less NOx removed", 10), ("sensor drift", 10), ("sensor drift", 30)]
HORIZON = 1800
MIN_TARGET = 20


def target_mask(starts, origin):
    # Windows cover [start, start + 300). No sample can belong to both history and target.
    return (starts >= origin) & (starts + method.WINDOW <= origin + HORIZON)


def examples(name, trip, group):
    if analyse.fill_clock(trip) is not trip:  # the published fit left out every recording with a jump
        raise ValueError("not one row per second")
    w = features.window_table(trip)
    if len(w) < analyse.MIN_TOTAL:
        return
    half = len(w) // 2
    normal = w.ratio.to_numpy()[:half]
    split = int(w.start_row.iloc[half + analyse.SKIP])
    ref, _ = coldkey.reference(trip.iloc[:split])
    part = trip.iloc[split:].reset_index(drop=True)
    for kind, size in CASES:
        now = features.window_table(features.inject(part, kind, size, ref))
        starts = now.start_row.to_numpy()
        v = method.log_ratio(now.ratio)
        own = np.median(method.log_ratio(normal))
        for i in range(59, len(starts), 5):
            origin = starts[i] + method.WINDOW
            if origin + HORIZON > len(part):
                break
            if not outlook.recent(starts[: i + 1], origin):
                continue
            target = v[target_mask(starts, origin)]
            last, terms = outlook.inputs(v[i - 59 : i + 1], own)
            yield dict(
                group=group,
                truck=name,
                kind=f"{kind} {size}",
                last=last,
                terms=terms,
                target=np.median(target) if len(target) >= MIN_TARGET else np.nan,
            )


def build():
    for year in ("2016", "2018", "sealed"):
        for path in sorted(Path("data/cache", year).glob("*.parquet")):
            name = path.name.split("__")[0]
            if name == "GCEXH0408BAP_229":
                continue
            try:
                yield from examples(name, pd.read_parquet(path), "test" if year == "sealed" else "dev")
            except ValueError as e:
                if "one row per second" not in str(e):
                    raise
                print("Excluded irregular recording", path.name)


def fit(data):
    x = np.stack(data.terms)
    y = (data.target - data["last"]).to_numpy()
    weights = data.weight.to_numpy() * np.where(data.kind == "healthy 0", 3, 1)
    w = weights.copy()
    for _ in range(31):
        a = x.T * w
        beta = np.linalg.solve(a @ x + np.eye(x.shape[1]), a @ y)
        w = weights / np.maximum(np.abs(y - x @ beta), 0.02)
    return beta


def errors(d, beta):
    return (d.target - d["last"] - np.stack(d.terms) @ beta).abs()


def main():
    all_rows = pd.DataFrame(build())
    d = all_rows.dropna(subset=["target"]).copy()
    d["weight"] = 1 / d.groupby(["group", "truck", "kind"]).truck.transform("size")
    dev, test = d[d.group == "dev"].copy(), d[d.group == "test"].copy()
    family = dev.truck.str.split("_").str[0]
    for key in family.unique():
        mask = family == key
        dev.loc[mask, "error"] = errors(dev[mask], fit(dev[~mask]))
    ranked = dev.sort_values("error")
    band = round(float(ranked.error.iloc[np.searchsorted(ranked.weight.cumsum(), dev.weight.sum() * 0.8)]), 6)
    beta = fit(dev).round(6)
    test["forecast"] = errors(test, beta)
    test["persistence"] = (test.target - test["last"]).abs()
    test["covered"] = test.forecast <= band
    result = test.groupby(["kind", "truck"])[["forecast", "persistence", "covered"]].mean().groupby(level=0).mean()
    lines = [
        "NOxPrint 1.4 retrospective reanalysis. Mean absolute log errors, equal truck weight.",
        "60 recent windows, target fully within the next 1800 seconds, at least 20 of 26 windows.",
        f"Weights {beta.tolist()}  Development family holdout 80% band {band}",
    ]
    for k, part in [("dev", dev), ("test", test)]:
        lines.append(
            f"{k}: {part.truck.nunique()} trucks, {len(part)} eligible of {sum(all_rows.group == k)} candidate forecasts across four conditions"
        )
    lines.append(result.round(5).to_string())
    text = "\n".join(lines) + "\n"
    text = "\n".join(line.rstrip() for line in text.splitlines()) + "\n"
    print(text)
    Path("experiments/forecast_v14.txt").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
