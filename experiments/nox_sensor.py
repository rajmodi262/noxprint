"""A NOx sensor made of software that corrects itself with the machine's own older readings. Rules: docs/NOX_SENSOR_RULE.md
python experiments/nox_sensor.py turbine | dev | exam"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import ExtraTreesRegressor

RAW, OUT = Path("data/raw"), Path("experiments")
STATE = {"dev": "co", "exam": "ok"}
BREAK, WEEK, LEAST = 24, 168, 24  # running hours: the analyser is silent, readings behind one level, fewest readings
FIRST, STEP, LEAF = 500, 250, 10  # running hours before the first estimate and between two new forests
JUDGE, TRUST = 1000, (0.0, 0.25, 0.5, 0.75, 1.0)  # past forecasts that decide how much the model counts
INPUTS = ["share", "load", "heat_rate", "hours_on", "change"]
NUMBERS = {
    "load": "Gross Load (MW)",
    "heat": "Heat Input (mmBtu)",
    "nox": "NOx Rate (lbs/mmBtu)",
    "run": "Operating Time",
}


def forest(leaf, trees=100, jobs=1):
    return ExtraTreesRegressor(trees, min_samples_leaf=leaf, n_jobs=jobs, random_state=0)


def recent(values, window=WEEK):
    """Median of `window` readings that are all at least BREAK rows old."""
    return pd.Series(np.asarray(values, float)).shift(BREAK).rolling(window, min_periods=LEAST).median().to_numpy()


def turbine():
    """UCI gas turbine with the published split: learn from 2011 to 2013, check on 2014 and 2015."""
    d = pd.concat(
        [pd.read_csv(RAW / f"turbine/gt_{y}.csv").assign(year=y) for y in range(2011, 2016)], ignore_index=True
    )
    x, y, old = d.drop(columns=["NOX", "CO", "year"]), d.NOX.to_numpy(), (d.year < 2014).to_numpy()
    fixed = forest(3, 200, 8).fit(x[old], y[old]).predict(x)
    ways = {
        "model, never corrected": fixed,
        "own recent level only": recent(y),
        "model and own normal": fixed + recent(y - fixed),
    }
    lines = [
        f"UCI gas turbine: {old.sum()} rows to learn from, {(~old).sum()} rows from 2014 and 2015",
        "mean error in mg/m3 and R2",
    ]
    for name, p in ways.items():
        e = y[~old] - p[~old]
        lines.append(
            f"{name:24s}{np.abs(e).mean():6.2f}{1 - (e**2).sum() / ((y[~old] - y[~old].mean()) ** 2).sum():7.2f}"
        )
    return "\n".join(lines)


def load(state):
    """Gas turbines without a catalyst: full hours with a measured NOx rate."""
    d = pd.read_csv(RAW / f"plants/hourly-2024-{state}.csv", low_memory=False)
    d = d[
        d["Unit Type"].str.contains("Combined cycle|Combustion turbine", na=False)
        & d["Primary Fuel Type"].str.contains("Natural Gas", na=False)
        & ~d["NOx Controls"].str.contains("Catalytic", na=False)
    ]
    d = d.assign(**{k: pd.to_numeric(d[v], errors="coerce") for k, v in NUMBERS.items()})
    d["plant"], d["unit"] = d["Facility ID"], d["Facility ID"].astype(str) + "/" + d["Unit ID"].astype(str)
    d["time"] = pd.to_datetime(d.Date) + pd.to_timedelta(d.Hour, unit="h")
    d = d.sort_values(["unit", "time"]).drop_duplicates(["unit", "time"])
    on = d.run.fillna(0) > 0
    d["hours_on"] = on.groupby([d.unit, (~on).groupby(d.unit).cumsum()]).cumsum().clip(upper=48)
    d["change"] = (d.heat / d.groupby("unit").heat.shift() - 1).clip(-1, 1).fillna(0)
    d = d[
        (d.run == 1) & (d.load > 0) & (d.heat > 0) & (d.nox > 0) & (d["NOx Rate Measure Indicator"] == "Measured")
    ].copy()
    size = d.groupby("unit").nox.agg(["size", "median"])
    # the rate has three decimals: below 0.02 one step is more than 5%
    d = d[d.unit.isin(size.index[(size["size"] >= 1000) & (size["median"] >= 0.02)])].reset_index(drop=True)
    d["share"] = d.heat / d.groupby("unit").heat.transform(
        lambda s: s.expanding().max()
    )  # biggest hour so far, not of the year
    d["heat_rate"] = (d.heat / d.load).clip(upper=50)
    d["y"] = np.log(d.nox)
    return d


def sensor(d):
    """Estimates for one machine. The analyser counts as silent for the last BREAK running hours.
    own: recent level. model: a forest taught by this machine's past, moved to the recent level.
    sensor: the mix of the two that did best in this machine's recent past. wide: 90% of its past errors were smaller."""
    d = d.reset_index(drop=True)
    x, y, n = d[INPUTS], d.y.to_numpy(), len(d)
    own, model, mix, trust, wide = recent(y), *(np.full(n, np.nan) for _ in range(4))
    for s in range(FIRST, n, STEP):
        known, now = s - BREAK + 1, slice(s, min(s + STEP, n))  # rows before `known` have a reading that has arrived
        q = forest(LEAF).fit(x[:known], y[:known]).predict(x)
        model[now] = (q + recent(y - q))[now]
        seen = slice(max(FIRST, known - JUDGE), known)
        w = 0.0
        if known - FIRST >= STEP - BREAK:

            def error(w):
                return np.nanmean(np.abs(np.exp((1 - w) * own[seen] + w * model[seen] - y[seen]) - 1))

            w = min(TRUST, key=error)
            wide[now] = np.nanquantile(np.abs(mix[seen] - y[seen]), 0.9)
        trust[now], mix[now] = w, (1 - w) * own[now] + w * model[now]
    out = pd.DataFrame(
        dict(
            plant=d.plant, unit=d.unit, time=d.time, nox=d.nox, own=own, model=model, sensor=mix, trust=trust, wide=wide
        )
    )
    return out.iloc[FIRST:].dropna(subset=["own", "model"])


def summary(p):
    """One row for each machine: mean error in percent of the reading, and how often the 90% range held."""
    t = (
        pd.DataFrame({k: (np.exp(p[k]) / p.nox - 1).abs() * 100 for k in ("own", "model", "sensor")})
        .groupby(p.unit)
        .mean()
    )
    ranged = p.dropna(subset=["wide"])
    t["in_range"] = ((ranged.sensor - np.log(ranged.nox)).abs() <= ranged.wide + 1e-9).groupby(ranged.unit).mean() * 100
    t["trust"], t["hours"], t["plant"] = (
        p.groupby("unit").trust.mean(),
        p.groupby("unit").size(),
        p.groupby("unit").plant.first(),
    )
    return t


def judge(t, seen):
    """The three locked rules."""
    gain = lambda x: (1 - x.sensor.mean() / x.own.mean()) * 100  # noqa: E731
    rng, plants = np.random.default_rng(0), [x for _, x in t.groupby("plant")]
    again = [gain(pd.concat([plants[i] for i in rng.integers(0, len(plants), len(plants))])) for _ in range(2000)]
    low, high = np.percentile(again, [2.5, 97.5])
    worse, held = (t.sensor > t.own * 1.10).mean() * 100, t.in_range.median()
    mark = lambda ok: "(seen data)" if seen else "PASS" if ok else "FAIL"  # noqa: E731
    return [
        f"{len(t)} machines in {len(plants)} plants, {t.hours.sum():.0f} hours judged",
        f"mean error: own recent level {t.own.mean():.2f}%, model {t.model.mean():.2f}%, sensor {t.sensor.mean():.2f}%",
        f"S1 error lower by {gain(t):.1f}% (95% range over plants {low:.1f} to {high:.1f})  {mark(gain(t) >= 5)}",
        f"S2 machines made worse by more than a tenth: {worse:.0f}%  {mark(worse <= 10)}",
        f"S3 90% range held for {held:.0f}% of the hours (middle machine)  {mark(85 <= held <= 95)}",
    ]


def main(step):
    if step == "turbine":
        text = turbine()
    else:
        d = load(STATE[step])
        p = pd.concat(Parallel(8)(delayed(sensor)(x) for _, x in d.groupby("unit")), ignore_index=True)
        t = summary(p)
        text = "\n".join(
            [f"EPA hourly data 2024, {STATE[step].upper()}", *judge(t, step == "dev"), "", t.round(2).to_string()]
        )
    (OUT / f"nox_sensor_{step}.txt").write_text(text + "\n", encoding="utf8")
    print(text)


if __name__ == "__main__":
    main(sys.argv[1])
