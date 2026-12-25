"""Same Road score: a truck's NOx level with the effect of its driving taken out. Rules: docs/SAME_ROAD_RULE.md
python experiments/same_road.py dev | exam"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import SplineTransformer

sys.path[:0] = ["src", "experiments"]
from alarm_limit import recordings  # noqa: E402  every recording once, copies left out
from expected_nox import FULL, who, windowed  # noqa: E402
from noxprint import method as M  # noqa: E402

CACHE, OUT = Path("data/cache"), Path("experiments")
HEAT = ["exhaust_10"]
SPLITS = {"cool / hot exhaust": "exhaust_10", "light / heavy work": "power", "slow / fast": "speed"}
LEAST, HALF = 40, 15  # windows in a recording and in each half


def boosting():
    return HistGradientBoostingRegressor(
        loss="absolute_error", max_iter=120, learning_rate=0.06, max_leaf_nodes=12, min_samples_leaf=80, random_state=0
    )


def curve():
    return make_pipeline(SplineTransformer(5, degree=1, knots="quantile"), LinearRegression())


class Road:
    """How log NOx per CO2 moves with the driving, inside one recording. A truck's own level is taken out first."""

    def __init__(self, columns=FULL, make=boosting):
        self.columns, self.make = columns, make

    def fit(self, d):
        d = d.dropna(subset=self.columns) if self.make is curve else d
        weight, level = 1 / d.groupby("file").y.transform("size"), d.groupby("file").y.transform("median")
        for _ in range(3):  # level and driving explain each other, so they are fitted in turn
            self.m = self.make()
            key = "linearregression__sample_weight" if self.make is curve else "sample_weight"
            self.m.fit(d[self.columns], d.y - level, **{key: weight})
            level = (d.y - self.m.predict(d[self.columns])).groupby(d.file).transform("median")
        return self

    def remove(self, d):
        x = d[self.columns]
        return d.y - self.m.predict(x.fillna(x.median()) if self.make is curve else x)


def tidy(parts):
    d = pd.concat(
        [w.assign(y=M.log_ratio(w.ratio), file=f, family=g) for f, g, w in parts if len(w) >= LEAST], ignore_index=True
    )
    return d[np.isfinite(d.y)].reset_index(drop=True)


def seen():
    """2011 to 2016 and 2018, as windows already made for docs/EXPECTED_NOX.md."""
    trips = [t for s in ("dev", "exam") for t in joblib.load(CACHE / f"expected_{s}.pkl")]
    return tidy([(t["file"], t["family"].replace(".", ""), t["all"]) for t in trips])


def one(path):
    return path.stem, who(path)[1].replace(".", ""), windowed(pd.read_parquet(path))


def fresh(families):
    """2017, 2019 and 2021, without engine families the model has learned from."""
    files = [p for y in ("2017", "sealed") for p in recordings(y) if who(p)[1].replace(".", "") not in families]
    with ProcessPoolExecutor(8) as pool:
        return tidy(list(pool.map(one, files)))


def gaps(d, value):
    """|difference| in log level between the two halves of each recording, one column per way to split it."""
    out, both = {}, {}
    for name, c in SPLITS.items():
        x = d.dropna(subset=[c])
        high = (x[c] > x.groupby("file")[c].transform("median")).astype(int)
        g = x.groupby(["file", high.rename("high")])[value].agg(["median", "size"]).unstack()
        g = g[(g["size"] >= HALF).all(axis=1)]["median"]
        out[name], both[name] = (g[0] - g[1]).abs(), spearmanr(g[0], g[1])[0]
    return pd.DataFrame(out), both


def table(d, ways):
    rows = []
    for w in ways:
        g, r = gaps(d, w)
        rows.append([w, *np.exp(g.median()), *r.values(), np.exp(g.mean(axis=1).median())])
    names = [*(f"{k} x" for k in SPLITS), *(f"{k} rank" for k in SPLITS), "all x"]
    return pd.DataFrame(rows, columns=["way", *names]).set_index("way").round(3)


def judge(d, value="score"):
    """The three locked rules, and what they rest on."""
    raw, new = gaps(d, "raw")[0], gaps(d, value)[0]
    change = (new - raw).mean(axis=1).dropna()
    family = d.groupby("file").family.first().reindex(change.index)
    by = [x.to_numpy() for _, x in change.groupby(family)]
    rng = np.random.default_rng(0)
    again = [np.concatenate([by[i] for i in rng.integers(0, len(by), len(by))]).mean() for _ in range(4000)]
    low, high = np.percentile(again, [2.5, 97.5])
    c = "cool / hot exhaust"
    smaller = (1 - new[c].median() / raw[c].median()) * 100
    worse = (change > np.log(1.1)).mean() * 100
    return change, {
        "R1": (
            smaller >= 15,
            f"typical cool / hot gap {np.exp(raw[c].median()):.2f}x -> {np.exp(new[c].median()):.2f}x, {smaller:.0f}% smaller",
        ),
        "R2": (
            high < 0,
            f"mean change over three ways {change.mean():.3f} (95% range over families {low:.3f} to {high:.3f})",
        ),
        "R3": (worse <= 25, f"recordings with a gap more than 1.1 times larger: {worse:.0f}% of {len(change)}"),
    }


def scores(d):
    """One row for each recording: how many times the middle recording's NOx per CO2, before and after."""
    g = d.groupby("file")
    t = pd.DataFrame(
        {"family": g.family.first(), "windows": g.size(), "raw": g.raw.median(), "score": g.score.median()}
    )
    t[["raw", "score"]] = np.exp(t[["raw", "score"]] - t[["raw", "score"]].median())
    t["same_road_moves_it"] = t.score / t.raw
    return t.sort_values("score", ascending=False).round(3)


def dev(d):
    ways = {"model": (FULL, boosting), "heat model": (HEAT, boosting), "heat curve": (HEAT, curve)}
    jobs = [(name, how, a, b) for name, how in ways.items() for a, b in GroupKFold(5).split(d, groups=d.family)]
    done = joblib.Parallel(5)(
        joblib.delayed(lambda how, a, b: Road(*how).fit(d.iloc[a]).remove(d.iloc[b]))(*j[1:]) for j in jobs
    )
    for (name, _, _, b), left in zip(jobs, done):
        d.loc[b, name] = left
    return ["raw", *ways]


def main(step):
    d = seen()
    d["raw"] = d.y
    if step == "dev":
        ways, title = dev(d), "Seen data, 2011 to 2016 and 2018, five parts by engine family"
        d["score"] = d.model
    else:
        road, families = Road().fit(d), set(d.family)
        d = fresh(families)
        assert not families & set(d.family)
        d["raw"], d["score"] = d.y, road.remove(d)
        ways, title = ["raw", "score"], "Exam on 2017, 2019 and 2021, opened once for this question"
        scores(d).to_csv(OUT / "same_road_scores.csv")
    change, rules = judge(d)
    lines = [
        title,
        f"{d.file.nunique()} recordings, {d.family.nunique()} engine families, {len(d)} five-minute windows",
        "",
    ]
    lines += [
        f"{k} {'(seen data)' if step == 'dev' else 'PASS' if ok else 'FAIL'}: {text}" for k, (ok, text) in rules.items()
    ]
    better = change.groupby(d.groupby("file").family.first()).mean() < 0
    lines += [
        "",
        f"closer in {(change < 0).mean():.0%} of recordings and in {better.sum()} of {len(better)} families",
        "",
    ]
    text = "\n".join([*lines, table(d, ways).T.to_string()])
    (OUT / f"same_road_{step}.txt").write_text(text + "\n", encoding="utf8")
    print(text)


if __name__ == "__main__":
    main(sys.argv[1])
