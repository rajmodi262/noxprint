"""Extra numbers for the frozen model, worked out after the sealed test. Nothing is retrained or tuned here. Writes more_results.txt and per_truck.csv."""

import io, sys, warnings

warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, json, joblib

sys.path[:0] = ["src", "experiments"]
from noxprint import features as X
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss, confusion_matrix

F = json.load(open("models/frozen.json"))
A = pd.read_parquet("data/cache/sealed.parquet")
P = joblib.load("models/noxprint.joblib").predict_proba(A[F["columns"]])
s = 1 - P[:, 0]
L = F["limits"]["ML"]
out = io.StringIO()


def say(*a):
    print(*a)
    print(*a, file=out)


A["flag"], A["score"], A["family"] = s > L, s, A.truck.str.split("_").str[0]
A["said"] = np.where(A.flag, np.array(X.CLASSES)[1 + P[:, 1:].argmax(1)], "healthy")
A["k"] = A.kind + A["size"].map(lambda v: f" {v:g}" if v else "")
rng = np.random.default_rng(0)
T = A.groupby(["truck", "k"]).flag.mean().mul(100).unstack()
trucks = T.index


def ci(v):
    v = v.dropna().to_numpy()
    b = v[rng.integers(len(v), size=(5000, len(v)))].mean(1)
    return f"{v.mean():.1f}% [{np.quantile(b, 0.025):.1f}, {np.quantile(b, 0.975):.1f}]"


say("Share of half-hour checks flagged, mean over trucks, 95% range from resampling trucks")
[say(f"  {k:22s} {ci(T[k])}") for k in T]
any_ = A.groupby(["truck", "k"]).flag.any().unstack().mean().mul(100)
say("\nTrucks with at least one alarm, %\n" + any_.round(0).to_string())
h = A.kind == "healthy"
W = 1 / A.groupby(["truck", "k"]).k.transform("size")
say("\nHow well the score separates fault from no fault (trucks weighted equally)")
for k in sorted(set(A.k) - {"healthy"}):
    q = h | (A.k == k)
    say(
        f"  {k:22s} ROC AUC {roc_auc_score(~h[q], s[q], sample_weight=W[q]):.3f}  average precision {average_precision_score(~h[q], s[q], sample_weight=W[q]):.3f}"
    )
say("\nConfusion matrix, % of checks, trucks equal (row = added, column = said)")
C = pd.crosstab(A.k, A.said, values=W, aggfunc="sum")
say((C.div(C.sum(1), axis=0) * 100).round(0).fillna(0).to_string())
m = A.k.isin(["healthy", "less NOx removed 5", "sensor drift 10", "sensor stuck"])
tp = W[m & ~h & A.flag].sum()
fp = W[m & h & A.flag].sum()
fn = W[m & ~h & ~A.flag].sum()
say(
    f"\nIf each of the 3 faults is as common as no fault: precision {tp / (tp + fp) * 100:.1f}%, recall {tp / (tp + fn) * 100:.1f}%, F1 {2 * tp / (2 * tp + fp + fn):.2f}"
)
r, f = tp / (tp + fn), T["healthy"].mean() / 100
for b in (0.01, 0.05, 0.2):
    say(f"If {b * 100:.0f}% of checks really had a fault: precision {b * r / (b * r + (1 - b) * f) * 100:.0f}%")
say(f"Brier score, fault or no fault on the same set: {brier_score_loss(~h[m], s[m], sample_weight=W[m]):.3f}")
bins = pd.cut(s[m], [0, 0.1, 0.3, 0.5, 0.7, 0.9, 1], include_lowest=True)
say(
    "\nCalibration: score range, share that had a fault\n"
    + pd.DataFrame(
        {"share": (~h[m]).groupby(np.asarray(bins)).mean(), "checks": (~h[m]).groupby(np.asarray(bins)).size()}
    )
    .round(2)
    .to_string()
)
d = []
for (t, k), g in A[~h].groupby(["truck", "k"], sort=False):
    i = np.flatnonzero(g.flag.to_numpy())
    d.append((t, k, i[0] if len(i) else np.nan))
D = pd.DataFrame(d, columns=["truck", "k", "first"]).groupby("k")["first"]
say(
    "\nChecks (one per minute of driving) from the first full half hour until the first alarm, trucks with an alarm\n"
    + D.quantile([0.25, 0.5, 0.9]).unstack().round(0).to_string()
)
fam = A.groupby(["family", "k", "truck"]).flag.mean().mul(100).groupby(["family", "k"]).mean().unstack().round(0)
fam.insert(0, "trucks", A.groupby("family").truck.nunique())
say("\nBy engine family, % flagged\n" + fam.to_string())
B = A[m].reset_index(drop=True)
y = B.kind != "healthy"
w = W[m].to_numpy()
mod = joblib.load("models/noxprint.joblib")
base = roc_auc_score(y, 1 - mod.predict_proba(B[F["columns"]])[:, 0], sample_weight=w)
imp = {}
for c in F["columns"]:
    Z = B[F["columns"]].copy()
    Z[c] = rng.permutation(Z[c].to_numpy())
    imp[c] = base - roc_auc_score(y, 1 - mod.predict_proba(Z)[:, 0], sample_weight=w)
say(
    f"\nFall in ROC AUC (from {base:.3f}) when one feature is shuffled\n"
    + pd.Series(imp).sort_values(ascending=False).round(3).to_string()
)
hr = A.groupby("truck").has_ref.first()
say(
    "\nWith and without its own cold reference, 5-point loss flagged: %.0f%% (%d trucks) and %.0f%% (%d trucks)"
    % (T["less NOx removed 5"][hr].mean(), hr.sum(), T["less NOx removed 5"][~hr].mean(), (~hr).sum())
)
T["median_ratio_level"] = A[h].groupby("truck").lvl_med.median()
say(
    "\nTrucks by their normal NOx level (log), 5-point loss flagged\n"
    + T.groupby(pd.qcut(T.median_ratio_level, 3, labels=["low", "middle", "high"]))["less NOx removed 5"]
    .mean()
    .round(0)
    .to_string()
)
say("\nMissed 5-point loss completely:", ", ".join(T.index[T["less NOx removed 5"] == 0]))
say("False alarms with nothing added:", ", ".join(f"{t} {v:.0f}%" for t, v in T["healthy"][T["healthy"] > 0].items()))
T.round(1).to_csv("experiments/per_truck.csv")
open("experiments/more_results.txt", "w").write(out.getvalue())
