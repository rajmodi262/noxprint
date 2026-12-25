"""Expected NOx and short trips. Rules: docs/EXPECTED_NOX_RULE.md. python experiments/expected_nox.py build | dev | freeze | exam"""

import json
import sys
import warnings
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold

sys.path.insert(0, "src")
sys.path.insert(0, "experiments")
from ml import model  # noqa: E402  the same classifier settings as the app's model
from noxprint import analyse, coldkey  # noqa: E402
from noxprint import features as X  # noqa: E402
from noxprint import method as M  # noqa: E402

CACHE = Path("data/cache")
USED = json.loads(Path("models/frozen.json").read_text())["columns"]
FEW = ["co2", "co2_sd", "exhaust", "exhaust_sd", "exhaust_10", "exhaust_30", "co2_10"]
FULL = FEW + ["power", "boost", "speed", "speed_sd", "intake", "coolant"]
GAP = ["gap_med", "gap_lo", "gap_hi", "gap_z", "gap_slope", "gap_spread", "condition"]
TEST = [("healthy", 0), ("less NOx removed", 5), ("less NOx removed", 10), ("sensor drift", 10), ("sensor drift", 30),
        ("sensor stuck", 0)]  # fmt: skip
LONG, SHORT = 30, 15  # windows in one check
LEAST = 15  # windows in the shortest normal
RATE = 0.02


def who(path):
    """(engine, family) from the two naming styles of the cached files."""
    engine, rest = path.stem.split("__")
    part = engine.split("_")
    if part[0].isdigit():  # 2011_ACEXH0408BAH__126
        return f"{engine}_{rest}", part[1]
    return engine, part[0].replace("2016-", "")


def conditions(d, w):
    """What the engine was doing in each window. NOx is not used here."""
    row = w.start_row.to_numpy()[:, None] + np.arange(M.WINDOW)

    def past(c, seconds):
        """Mean over the time before the window ends: a catalyst answers to heat with a delay."""
        v = d[c].to_numpy(float)
        ok = np.isfinite(v)
        total, count = np.r_[0, np.cumsum(np.where(ok, v, 0))], np.r_[0, np.cumsum(ok)]
        end = w.start_row.to_numpy() + M.WINDOW
        start = np.maximum(end - seconds, 0)
        n = count[end] - count[start]
        return np.where(n > 60, (total[end] - total[start]) / np.maximum(n, 1), np.nan)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")

        def mean(c):
            return np.nanmean(d[c].to_numpy(float)[row], axis=1)

        def sd(c):
            return np.nanstd(d[c].to_numpy(float)[row], axis=1)

        return pd.DataFrame(
            {
                "co2": np.log(mean("co2_gs") + 0.1), "co2_sd": sd("co2_gs"), "co2_10": np.log(past("co2_gs", 600) + 0.1),
                "exhaust_sd": sd("exhaust_c"),
                "exhaust_10": past("exhaust_c", 600), "exhaust_30": past("exhaust_c", 1800),
                "power": mean("power_kw"), "boost": mean("boost_bar"), "speed": mean("speed_kmh"), "speed_sd": sd("speed_kmh"),
                "intake": mean("intake_c"), "coolant": mean("coolant_c"),
            }
        )  # fmt: skip


def windowed(d):
    w = X.window_table(d)
    return w if w.empty else pd.concat([w, conditions(d, w)], axis=1)


def prepare(path):
    """All windows of one recording: its normal half, and the second half with each simulated fault."""
    d = pd.read_parquet(path)
    engine, family = who(path)
    w = windowed(d)
    out = {"file": path.stem, "engine": engine, "family": family, "windows": len(w), "all": w, "cases": {}}
    if len(w) < 2 * LEAST + analyse.SKIP or analyse.frozen_at(d) is not None:
        return out
    h = len(w) // 2
    split = int(w.start_row.iloc[h + analyse.SKIP])
    ref = coldkey.reference(d.iloc[:split])[0]
    rest = d.iloc[split:].reset_index(drop=True)
    rng = np.random.default_rng(zlib.crc32(path.stem.encode()))
    extra = [("less NOx removed", s) for s in rng.uniform(1.5, 15, 3)] + [
        ("sensor drift", s) for s in np.exp(rng.uniform(np.log(5), np.log(60), 3))
    ]
    for kind, size in TEST + extra:
        now = windowed(X.inject(rest, kind, size, ref))
        # heat history that crosses the split belongs to the whole recording, and a NOx fault does not change it
        if len(now):
            same = w.set_index("start_row")
            keep = (now.start_row + split).isin(same.index)
            now = now[keep].reset_index(drop=True)
            now[FULL] = same.loc[now.start_row + split, FULL].to_numpy()
        out["cases"][kind, float(size), (kind, size) not in TEST] = now
    out.update(normal=w.iloc[:h], ref=ref)
    return out


def gate(starts, n):
    """Checks without a long gap. For 30 windows these are the limits of version 1.4."""
    if len(starts) < n:
        return np.empty(0, int)
    g = np.lib.stride_tricks.sliding_window_view(starts, n)
    span = g[:, -1] - g[:, 0] + M.WINDOW
    allowed = analyse.MAX_SPAN if n == LONG else 30 * 60
    return np.flatnonzero((span <= allowed) & (np.diff(g, axis=1).max(axis=1) <= analyse.MAX_STEP))


def by_long(t):
    return t["windows"] >= analyse.MIN_TOTAL and any(
        len(now) >= M.MIN_WINDOWS and len(gate(now.start_row.to_numpy(), LONG)) for now in list(t["cases"].values())[:1]
    )


class Expected:
    """How log NOx per CO2 moves with the working condition, after taking out each engine's own level."""

    def __init__(self, columns):
        self.columns = columns

    def fit(self, trips):
        T = pd.concat([t["all"].assign(engine=t["engine"]) for t in trips if len(t["all"])], ignore_index=True)
        y, weight = M.log_ratio(T.ratio), 1 / T.groupby("engine").ratio.transform("size")
        level = pd.Series(y).groupby(T.engine).transform("median")
        for _ in range(3):  # level and condition explain each other, so they are fitted in turn
            self.m = HistGradientBoostingRegressor(
                loss="absolute_error", max_iter=120, learning_rate=0.06, max_leaf_nodes=12, min_samples_leaf=80,
                l2_regularization=5, random_state=0,
            ).fit(T[self.columns], y - level, sample_weight=weight)  # fmt: skip
            left = pd.Series(y - self.m.predict(T[self.columns]))
            level = left.groupby(T.engine).transform("median")
        own = left.groupby(T.engine).median()
        self.middle = float(own.median())
        self.between = float(own.std())
        self.within = float((left - level).abs().groupby(T.engine).median().median() * 1.4826)
        return self

    def __call__(self, w):
        return self.m.predict(w[self.columns])


def rows(t, e, n, normal=None):
    """Features of every valid check of n windows, for each simulated case."""
    normal = t["normal"] if normal is None else normal
    gap0 = M.log_ratio(normal.ratio) - e(normal)
    # Neighbouring windows share four of five minutes, so five windows count as one reading.
    trust = e.between**2 / (e.between**2 + e.within**2 / max(len(normal) / 5, 1))
    level = trust * np.median(gap0) + (1 - trust) * e.middle
    spread = max(1.4826 * np.median(abs(gap0 - np.median(gap0))), 0.2)
    before, keep, X.M.PERSIST = np.median(e(normal)), X.M.PERSIST, n
    out = []
    try:
        for (kind, size, extra), now in t["cases"].items():
            ok = gate(now.start_row.to_numpy(), n)
            if not len(ok):
                continue
            F = pd.DataFrame(X.patterns(normal, now, t["ref"]), columns=X.NAMES)
            want = e(now)
            g = np.lib.stride_tricks.sliding_window_view(M.log_ratio(now.ratio) - want - level, n)
            c = np.lib.stride_tricks.sliding_window_view(want - before, n)
            time = np.arange(n) - (n - 1) / 2
            F["gap_lo"], F["gap_med"], F["gap_hi"] = np.quantile(g, [0.25, 0.5, 0.75], axis=1)
            F["gap_z"], F["gap_slope"], F["gap_spread"] = F.gap_med / spread, g @ time / (time @ time), g.std(axis=1)
            F["condition"], F["normal_n"] = np.median(c, axis=1), len(normal)
            out.append(F.iloc[ok].assign(file=t["file"], engine=t["engine"], family=t["family"], kind=kind, size=size, extra=extra))  # fmt: skip
    finally:
        X.M.PERSIST = keep
    return out


def cut(t, g):
    """The last 15 to 44 windows before the split: what a short recording would have had as its normal."""
    n = min(len(t["normal"]), int(g.integers(LEAST, 45)))
    return t["normal"].iloc[-n:]


def table(trips, e, short):
    parts = []
    for t in trips:
        if not t["cases"]:
            continue
        if short:
            parts += rows(t, e, SHORT, cut(t, np.random.default_rng(zlib.crc32(t["file"].encode()))))
        elif by_long(t):
            parts += rows(t, e, LONG)
    return pd.concat(parts, ignore_index=True)


def features(name):
    return USED if name in ("A", "C, today's features") else USED + GAP + (["normal_n"] if name.startswith("C") else [])


KINDS = {"A": (FULL, 0), "B": (FULL, 0), "B, few signals": (FEW, 0), "C": (FEW, 1), "C, all signals": (FULL, 1),
         "C, today's features": (FEW, 1)}  # fmt: skip


def fit(T, columns):
    y = T.kind.map({c: i for i, c in enumerate(X.CLASSES)})
    w = 1 / T.groupby(["engine", "kind"]).kind.transform("size")
    # Neighbouring checks are nearly equal, so three models each take every third one. Their mean has far fewer ties than one.
    return [model().fit(T[columns].iloc[k::3], y.iloc[k::3], sample_weight=w.iloc[k::3]) for k in range(3)]


def score(models, F):
    return np.mean([1 - m.predict_proba(F)[:, 0] for m in models], axis=0)


def learn(trips, signals, short):
    """Training table whose expected values come from other families, as they will in use, and the final expected model."""
    fam = np.array([t["family"] for t in trips])
    parts = []
    for tr, te in GroupKFold(5).split(trips, groups=fam):
        parts.append(table([trips[i] for i in te], Expected(signals).fit([trips[i] for i in tr]), short))
    return pd.concat(parts, ignore_index=True), Expected(signals).fit(trips)


def fold(job):
    signals, short, k = job
    trips = joblib.load(CACHE / "expected_dev.pkl")
    tr, te = list(GroupKFold(6).split(trips, groups=[t["family"] for t in trips]))[k]
    T, e = learn([trips[i] for i in tr], signals, short)
    S = table([trips[i] for i in te], e, short)
    S = S[~S.extra].reset_index(drop=True)
    out = S[["file", "engine", "family", "kind", "size"]].copy()
    for name, key in KINDS.items():
        if key == (signals, short):
            out[name] = score(fit(T, features(name)), S[features(name)])
    return short, out


def limit(S, name):
    h = S[S.kind == "healthy"]
    return M.flag_limit([g.to_numpy() for _, g in h[name].groupby(h.file)], RATE)


def found_at(S, name, rates=(0.01, 0.02, 0.03, 0.05)):
    """Share of checks found at exactly equal false flag rates, ties shared out in proportion (the ROC curve)."""
    from sklearn.metrics import roc_curve

    h, out = S[S.kind == "healthy"], {}
    for (kind, size), f in S[S.kind != "healthy"].groupby(["kind", "size"]):
        both = pd.concat([h, f])
        w = 1 / both.groupby(["file", "kind"]).kind.transform("size")
        x, y, _ = roc_curve(both.kind != "healthy", both[name], sample_weight=w, drop_intermediate=False)
        out[kind, size] = np.interp(rates, x, y) * 100
    return pd.DataFrame(out, index=[f"{r:.0%}" for r in rates]).T.round(1)


def summary(S, limits):
    """Per version: share of checks flagged and share of recordings with an alarm."""
    out = {}
    for name, line in limits.items():
        s = S.dropna(subset=[name]) if name in S else S.iloc[:0]
        if len(s):
            g = (s[name] > line).groupby([s.kind, s["size"], s.file]).agg(["mean", "max"]).groupby(level=[0, 1])
            out[name, "checks %"], out[name, "recordings %"] = g["mean"].mean() * 100, g["max"].mean() * 100
    return pd.DataFrame(out).round(1)


def build(where, target):
    files = [p for y in where for p in sorted((CACHE / y).glob("*.parquet"))]
    with ProcessPoolExecutor(8) as pool:
        trips = list(pool.map(prepare, files, chunksize=4))
    joblib.dump(trips, CACHE / target)
    print(target, len(trips), "recordings,", sum(map(by_long, trips)), "judged by the 1.4 rules,",
          sum(bool(t["cases"]) for t in trips), "with enough windows for a short check")  # fmt: skip


def dev():
    groups = list(dict.fromkeys((tuple(s), n) for s, n in KINDS.values()))
    with ProcessPoolExecutor(12) as pool:
        parts = list(pool.map(fold, [(list(s), n, k) for s, n in groups for k in range(6)]))
    result = {}
    for short in (0, 1):
        frames = [p for n, p in parts if n == short]
        names = [k for k, v in KINDS.items() if v[1] == short]

        cols = {n: pd.concat([f for f in frames if n in f], ignore_index=True) for n in names}
        base = cols[names[0]][["file", "engine", "family", "kind", "size"]].copy()
        for n in names:
            assert (cols[n].file.to_numpy() == base.file.to_numpy()).all()
            base[n] = cols[n][n].to_numpy()
        result[short] = base
    return result


if __name__ == "__main__":
    step = sys.argv[1]
    if step == "build":
        build(("2016", "2018"), "expected_dev.pkl")
    if step == "dev":
        S = dev()
        joblib.dump(S, CACHE / "expected_dev_scores.pkl")
        for short, s in S.items():
            limits = {n: limit(s, n) for n, v in KINDS.items() if v[1] == short}
            print("\nshort checks" if short else "\n30-window checks", s.file.nunique(), "recordings", {k: round(v, 3) for k, v in limits.items()})
            print(summary(s, limits).to_string())
            print("\nchecks found % at equal false flag rates")
            print(pd.concat({n: found_at(s, n) for n in limits}, axis=1).to_string())
    if step == "freeze":
        trips, S, frozen = joblib.load(CACHE / "expected_dev.pkl"), joblib.load(CACHE / "expected_dev_scores.pkl"), {}
        for signals, short in dict.fromkeys((tuple(s), n) for s, n in KINDS.values()):
            T, e = learn(trips, list(signals), short)
            for name, key in KINDS.items():
                if (tuple(key[0]), key[1]) == (signals, short):
                    frozen[name] = {"expected": e, "models": fit(T, features(name)), "limit": limit(S[short], name)}
        joblib.dump(frozen, CACHE / "expected_frozen.pkl")
        print({k: round(v["limit"], 4) for k, v in frozen.items()})
    if step == "exam":
        build(("recall",), "expected_exam.pkl")
        trips, frozen = joblib.load(CACHE / "expected_exam.pkl"), joblib.load(CACHE / "expected_frozen.pkl")
        parts, judged = {}, {t["file"] for t in trips if t["cases"] and by_long(t)}
        for name, f in frozen.items():
            short = KINDS[name][1]
            use = [t for t in trips if t["cases"] and (t["file"] not in judged) == bool(short)]
            made = [x for t in use for x in rows(t, f["expected"], SHORT if short else LONG)]
            F = pd.concat([x[~x.extra] for x in made], ignore_index=True)
            s = parts.setdefault(short, F[["file", "engine", "family", "kind", "size"]].copy())
            s[name] = score(f["models"], F[features(name)])
            if name == "A":
                m, columns, app = analyse.load_model()
                s["app 1.4"] = 1 - m.predict_proba(F[columns])[:, 0]
        joblib.dump(parts, CACHE / "expected_exam_scores.pkl")
        lines = {k: v["limit"] for k, v in frozen.items()}
        L, C = parts[0], parts[1]
        B = "B, few signals"
        long_lines = {"app 1.4": app, **{k: v for k, v in lines.items() if not KINDS[k][1]}}
        short_lines = {k: v for k, v in lines.items() if KINDS[k][1]}
        out = [f"Exam on {len(trips)} recordings of 2011 to 2015, opened once. All faults are simulated.",
               f"30-window checks: {L.file.nunique()} recordings of {L.family.nunique()} families. Short checks: {C.file.nunique()} more recordings.",
               "", "Frozen limits, 30-window checks", summary(L, long_lines).to_string(),
               "", "Checks found % at equal false flag rates", pd.concat({n: found_at(L, n) for n in long_lines}, axis=1).to_string(),
               "", "Frozen limits, recordings that A cannot judge", summary(C, short_lines).to_string()]  # fmt: skip
        five = L[(L.kind == "less NOx removed") & (L["size"] == 5)]
        gain = pd.DataFrame({n: (five[n] > lines[n]).groupby([five.family, five.file]).mean() for n in ("A", B)}) * 100
        gain = gain[B] - gain["A"]
        rng, groups = np.random.default_rng(0), [g.to_numpy() for _, g in gain.groupby(level=0)]
        draws = [np.concatenate([groups[i] for i in rng.integers(len(groups), size=len(groups))]).mean() for _ in range(5000)]
        low, high = np.quantile(draws, [0.025, 0.975])
        equal = found_at(L, B).loc[("less NOx removed", 5.0), "2%"] - found_at(L, "A").loc[("less NOx removed", 5.0), "2%"]

        def alarms(S, name, kind="healthy", size=0.0):
            s = S[(S.kind == kind) & (S["size"] == size)]
            return (s[name] > lines[name]).groupby(s.file).max()

        a, b, c = alarms(L, "A"), alarms(L, B), alarms(C, "C")
        ten, share = alarms(C, "C", "less NOx removed", 10.0), (L.file.nunique() + C.file.nunique()) / len(trips)
        rules = [("E1", gain.mean() >= 5 and low > 0 and equal >= 5, f"B minus A {gain.mean():+.1f} points, 95% range {low:+.1f} to {high:+.1f}. At equal false flags {equal:+.1f}"),
                 ("E2", b.sum() <= a.sum(), f"unchanged recordings with an alarm: B {b.sum()} and A {a.sum()} of {len(a)}"),
                 ("E3", share >= 0.75, f"judged {100 * share:.0f}% of all recordings, by A alone {100 * L.file.nunique() / len(trips):.0f}%"),
                 ("E4", c.mean() <= a.mean(), f"unchanged recordings with an alarm: C {c.sum()} of {len(c)}, A {a.sum()} of {len(a)}"),
                 ("E5", ten.mean() >= 0.7, f"10-point loss: C raises an alarm on {ten.sum()} of {len(ten)}")]  # fmt: skip
        out += ["", "Rules"] + [f"{n} {'PASS' if ok else 'FAIL'}  {why}" for n, ok, why in rules]
        text = "\n".join(x.rstrip() for x in "\n".join(out).splitlines()) + "\n"
        Path("experiments/expected_nox.txt").write_text(text, encoding="utf-8")
        print(text)
