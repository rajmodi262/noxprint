"""More questions to the sealed result: single trucks, time, limits, agreement between methods. Uses the frozen model and changes nothing. Writes sealed_details.txt"""

import glob, json, os, sys, warnings

warnings.filterwarnings("ignore")
import joblib, numpy as np, pandas as pd
from scipy import stats

sys.path[:0] = ["src"]
from noxprint import analyse, features as X, method as M

out = []


def say(n, v):
    if isinstance(v, (pd.Series, dict)):
        v = "  ".join(
            f"{k}: {x:.3g}" if isinstance(x, (float, np.floating)) else f"{k}: {x}" for k, x in dict(v).items()
        )
    elif isinstance(v, (float, np.floating)):
        v = f"{v:.4g}"
    out.append(f"{n} = {v}")
    print(out[-1], flush=True)


def runs(f):
    d = np.diff(np.r_[0, np.asarray(f, int), 0])
    return np.flatnonzero(d == -1) - np.flatnonzero(d == 1)


A = pd.read_parquet("data/cache/sealed.parquet")
F = json.load(open("models/frozen.json"))
L = F["limits"]
P = joblib.load("models/noxprint.joblib").predict_proba(A[F["columns"]])
A["k"] = np.where(A["size"] > 0, A.kind + " " + A["size"].map("{:g}".format), A.kind)
A["s"] = 1 - P[:, 0]
A["on"] = A.s > L["ML"]
A["fx"] = A.fixed > L["fixed limit"]
A["said"] = np.array(X.CLASSES)[1:][P[:, 1:].argmax(1)]
A["i"] = A.groupby(["k", "truck"]).cumcount()
A["n"] = A.groupby(["k", "truck"]).i.transform("size")
A["pos"] = A.i / A.n
five, none = A[A.k == "less NOx removed 5"], A[A.k == "healthy"]
say("limit", L["ML"])
T = A.groupby(["k", "truck"]).on.mean().unstack(0) * 100
R = T["less NOx removed 5"]
say(
    "checks per trip: smallest, median, largest",
    f"{none.n.min()}, {none.groupby('truck').size().median():.0f}, {none.n.max()}",
)
say("pooled % flagged (long trips count more)", A.groupby("k").on.mean() * 100)
say("middle truck % flagged", T.median())
j = np.array([R.drop(t).mean() for t in R.index])
say("5-point result with one truck left out, lowest and highest", f"{j.min():.1f}, {j.max():.1f}")
f = pd.Series(R.index.str.split("_").str[0], R.index)
jf = [R[f != g].mean() for g in f.unique()]
say("5-point result with one family left out, lowest and highest", f"{min(jf):.1f}, {max(jf):.1f}")
say("trucks at 0%, 1-99%, 100% for 5 points", f"{(R == 0).sum()}, {((R > 0) & (R < 100)).sum()}, {(R == 100).sum()}")
say(
    "% flagged if the limit moves by -20, -10, +10% (none, 5 points)",
    ", ".join(
        f"{(none.s > L['ML'] * x).groupby(none.truck).mean().mean() * 100:.1f}/{(five.s > L['ML'] * x).groupby(five.truck).mean().mean() * 100:.0f}"
        for x in (0.8, 0.9, 1.1)
    ),
)
say(
    "5 points, first / middle / last third of checks",
    five.groupby([pd.cut(five.pos, [-0.1, 0.333, 0.667, 1], labels=["first", "middle", "last"]), "truck"])
    .on.mean()
    .groupby(level=0)
    .mean()
    * 100,
)
d10 = A[A.k == "sensor drift 10"]
say(
    "drift 10, first / middle / last third",
    d10.groupby([pd.cut(d10.pos, [-0.1, 0.333, 0.667, 1], labels=["first", "middle", "last"]), "truck"])
    .on.mean()
    .groupby(level=0)
    .mean()
    * 100,
)
E_ = A[A.on].groupby(["k", "truck"]).size().reset_index(name="c")
ep = A.groupby(["k", "truck"]).on.agg(lambda s: len(runs(s)))
say("separate alarm periods in trips with an alarm, mean", ep[ep > 0].groupby(level=0).mean())
lg = A.groupby(["k", "truck"]).on.agg(lambda s: max(runs(s), default=0))
say("longest alarm period in checks, median of trips with an alarm", lg[lg > 0].groupby(level=0).median())
la = A.groupby(["k", "truck"]).on.last()
an = A.groupby(["k", "truck"]).on.any()
say("% of trips with an alarm that still has it at the last check", (la[an].groupby(level=0).mean() * 100))
first = A[A.on].groupby(["k", "truck"]).first()
first["right"] = first.said == first.kind
last = A[A.on].groupby(["k", "truck"]).last()
last["right"] = last.said == last.kind
say("right name at the first alarm %", first.right.groupby(level=0).mean() * 100)
say("right name at the last alarm %", last.right.groupby(level=0).mean() * 100)
ch = A[A.on].groupby(["k", "truck"]).said.nunique()
say("% of alarmed trips where the name changes", (ch > 1).groupby(level=0).mean() * 100)
say(
    "5 points: % of checks flagged by both, only model, only fixed limit, none",
    ", ".join(
        f"{100 * x.groupby(five.truck).mean().mean():.0f}"
        for x in (five.on & five.fx, five.on & ~five.fx, ~five.on & five.fx, ~five.on & ~five.fx)
    ),
)
fx = five.groupby("truck").fx.mean() * 100
say(
    "trucks where model beats, ties, loses to the fixed limit at 5 points",
    f"{(R > fx).sum()}, {(R == fx).sum()}, {(R < fx).sum()}",
)
say("sign test p", stats.binomtest(int((R > fx).sum()), int((R != fx).sum())).pvalue)
say(
    "are hard trucks hard for every fault? rank correlation with 5 points",
    T.corr(method="spearman")["less NOx removed 5"].drop("healthy").round(2),
)
D = pd.read_csv("experiments/data_audit.csv")
D["t"] = D.truck.str.replace(r"-\d$", "", regex=True)
D = D.drop_duplicates("truck").set_index("truck")
x = D.reindex(R.index)
say(
    "5-point rate against trip facts, rank correlation",
    {
        c: float(R.corr(x[c], method="spearman"))
        for c in (
            "ratio_spread",
            "ratio_median",
            "windows",
            "idle_pct",
            "exhaust_mean",
            "cold_reference",
            "halves_change",
            "nox_mean",
        )
    },
)
say(
    "highest score with nothing added per truck, quarters and 95%",
    none.groupby("truck").s.max().quantile([0.25, 0.5, 0.75, 0.95]),
)
say("score with a 5-point loss, quarters", five.s.quantile([0.25, 0.5, 0.75]))
n = none.groupby("truck").on.any()
c = stats.binomtest(int(n.sum()), len(n)).proportion_ci(method="exact")
say("trucks with a false alarm", f"{n.sum()} of {len(n)}, 95% range {100 * c.low:.0f} to {100 * c.high:.0f}%")
w = 1 / A.groupby(["k", "truck"]).on.transform("size")
B = A[A.k.isin(["healthy", "less NOx removed 5", "sensor drift 10", "sensor stuck"])]
y = (B.kind != "healthy").to_numpy()
v = w[B.index] * np.where(y, 1 / 3, 1)
tp, fn, fp, tn = [v[m].sum() for m in (y & B.on, y & ~B.on, ~y & B.on, ~y & ~B.on)]
se, sp = tp / (tp + fn), tn / (fp + tn)
say(
    "equal mix of 5 points, drift 10, stuck: sensitivity, specificity, balanced accuracy, MCC",
    f"{se:.3f}, {sp:.3f}, {(se + sp) / 2:.3f}, {(tp * tn - fp * fn) / np.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn)):.3f}",
)
say(
    "miss rate among unflagged checks if 1%, 5% have a fault",
    ", ".join(f"{100 * b * (1 - se) / (b * (1 - se) + (1 - b) * sp):.2f}%" for b in (0.01, 0.05)),
)
p = np.clip(B.s, 1e-6, 1 - 1e-6)
say(
    "log loss, model and a constant guess",
    f"{np.average(-np.where(y, np.log(p), np.log(1 - p)), weights=v):.3f}, {-(0.5 * np.log(0.5) * 2):.3f}",
)
sd = R.std()
say("spread of the 5-point rate between trucks (points)", sd)
say("trucks needed for a 95% range of +-5 and +-3 points", f"{(1.96 * sd / 5) ** 2:.0f}, {(1.96 * sd / 3) ** 2:.0f}")
say("smallest gain that 61 trucks can show (80% power)", 2.8 * (R - fx).std() / np.sqrt(len(R)))
say(
    "drift 10: ppm added when the first alarm comes, median (rough: checks are about a minute)",
    (d10[d10.on].groupby("truck").i.first().add(34) / 60 * 10).median(),
)
# impossible NOx readings and long flat stretches in the recordings themselves
model = analyse.load_model() if hasattr(analyse, "load_model") else None


def result(d):
    r = analyse.analyse(d, model) if model is not None else analyse.analyse(d)
    return (r["status"], round(r.get("share", 0), 3))


for q in sorted(glob.glob("data/cache/*/*.parquet")):
    if os.path.basename(q) in ("train.parquet", "sealed.parquet"):
        continue
    d = pd.read_parquet(q)
    t = os.path.basename(q).split("__")[-1][:-8]
    hi = d.nox_ppm > 5000
    if hi.any():
        e = d.copy()
        e.loc[hi, ["nox_ppm", "nox_gs"]] = np.nan
        say(
            f"{t}: {hi.sum()} s over 5000 ppm, peak {d.nox_ppm.max():.0f}, result before and after removing them",
            f"{result(d)} {result(e)}",
        )
    r = d.nox_ppm.diff() == 0
    k = max(runs(r), default=0)
    if k > 600:
        a = np.flatnonzero(np.diff(np.r_[0, r.astype(int)]) == 1)[np.argmax(runs(r))]
        say(
            f"{t}: one value for {k / 60:.0f} min",
            f"{d.nox_ppm.iloc[a + 5]:.1f} ppm, usable there {100 * M.usable(d)[a : a + k].mean():.0f}%, mean speed {d.speed_kmh.iloc[a : a + k].mean():.0f} km/h, result {result(d)}",
        )
open("experiments/sealed_details.txt", "w", encoding="utf8").write("\n".join(out))
