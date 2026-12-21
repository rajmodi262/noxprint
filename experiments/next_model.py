"""Ideas for a next model, tried on the 73 development trucks with whole engine families left out. No sealed truck is used and the
app keeps its frozen model, so none of this is a result of NOxPrint. Writes next_model.txt"""

import sys
import warnings
from concurrent.futures import ProcessPoolExecutor

warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.gaussian_process import GaussianProcessClassifier
from sklearn.gaussian_process.kernels import RBF
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import average_precision_score, brier_score_loss, precision_recall_curve
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path[:0] = ["src", "experiments"]
import json

from ml import model, weights
from noxprint import features as X
from noxprint import method as M

USED = json.load(open("models/frozen.json"))["columns"]
LEVEL = [
    "lvl_med",
    "lvl_lo",
    "lvl_hi",
    "floor",
    "same_max",
    "same_med",
    "exhaust",
    "ref",
]  # not relative to the own normal
UP = ["lvl_med", "lvl_lo", "own_med", "own_lo", "own_z", "loss_med", "loss_lo"]
LOSS = "less NOx removed"


def split():
    A = pd.read_parquet("data/cache/train.parquet")
    return A, A.truck.str.split("_").str[0], A.kind.map({c: i for i, c in enumerate(X.CLASSES)})


def new_model(name):
    if name == "monotone":
        return HistGradientBoostingClassifier(
            max_iter=150, learning_rate=0.06, max_leaf_nodes=12, min_samples_leaf=60, l2_regularization=5, random_state=0,
            monotonic_cst={c: 1 for c in UP},
        )  # fmt: skip
    return model()


def fold(job):
    """Chance of any fault for the left-out families."""
    name, k = job
    A, fam, y = split()
    tr, te = list(GroupKFold(6).split(A, groups=fam))[k]
    tr, w = tr[::3], weights(A)
    if name == "gaussian process":
        tr = np.random.default_rng(0).choice(tr, 1500, replace=False)
        m = make_pipeline(StandardScaler(), GaussianProcessClassifier(1.0 * RBF(3.0), random_state=0))
        m.fit(A[USED].iloc[tr], (y.iloc[tr] > 0).astype(int))
        return name, te, m.predict_proba(A[USED].iloc[te])[:, 1]
    if name == "monotone":  # the library allows this only for two classes
        m = new_model(name).fit(A[USED].iloc[tr], (y.iloc[tr] > 0).astype(int), sample_weight=w.iloc[tr])
        return name, te, m.predict_proba(A[USED].iloc[te])[:, 1]
    cols = [c for c in USED if name != "without level features" or c not in LEVEL]
    cols = LEVEL if name == "only level features" else cols
    if name == "features with noise":
        g, part = np.random.default_rng(0), A[cols].iloc[tr]
        both = pd.concat([part, part + g.normal(0, 0.15, part.shape) * part.std().to_numpy()])
        m = model().fit(both, np.r_[y.iloc[tr], y.iloc[tr]], sample_weight=np.r_[w.iloc[tr], w.iloc[tr]])
    else:
        m = model().fit(A[cols].iloc[tr], y.iloc[tr], sample_weight=w.iloc[tr])
    return name, te, 1 - m.predict_proba(A[cols].iloc[te])[:, 0]


def size_fold(k):
    """Points lost, with a range that should hold 90% of the trucks (conformal: the spread of errors on other families)."""
    A, fam, _ = split()
    L = A[A.kind.isin(["healthy", LOSS])].reset_index(drop=True)
    f = fam[A.kind.isin(["healthy", LOSS])].reset_index(drop=True)
    tr, te = list(GroupKFold(6).split(L, groups=f))[k]
    te = te[~L.extra.to_numpy()[te]]
    fit, hold = list(GroupKFold(3).split(tr, groups=f.iloc[tr]))[0]
    fit, hold = tr[fit], tr[hold]
    m = HistGradientBoostingRegressor(
        max_iter=150, learning_rate=0.06, max_leaf_nodes=12, min_samples_leaf=60, random_state=0
    )
    m.fit(L[USED].iloc[fit], L["size"].iloc[fit])
    by = lambda i: (
        L.iloc[i].assign(said=m.predict(L[USED].iloc[i])).groupby(["truck", "size"]).said.median().reset_index()
    )
    a, b = by(hold), by(te)
    b["half"] = np.quantile(abs(a.said - a["size"]), 0.9)
    return b


NAMES = [
    "as it is",
    "without level features",
    "only level features",
    "monotone",
    "features with noise",
    "gaussian process",
]

if __name__ == "__main__":
    A, fam, y = split()
    t = ~A.extra.to_numpy()
    B, fault = A[t].reset_index(drop=True), (y[t] > 0).to_numpy()
    P = {n: np.zeros(len(A)) for n in NAMES}
    with ProcessPoolExecutor(8) as pool:
        for name, te, p in pool.map(fold, [(n, k) for n in NAMES for k in range(6)]):
            P[name][te] = p
        sizes = pd.concat(pool.map(size_fold, range(6)))
    rows, w = {}, weights(B).to_numpy()
    for n, p in P.items():
        s = pd.Series(p[t])
        ok = B.kind == "healthy"
        limit = M.flag_limit([g.to_numpy() for _, g in s[ok].groupby(B.truck[ok])])
        D = (s > limit).groupby([B.kind, B["size"], B.truck]).mean().groupby(level=[0, 1]).mean() * 100
        rows[n] = [D[LOSS, 2.0], D[LOSS, 5.0], D[LOSS, 10.0], D["sensor drift", 10.0], D["sensor stuck", 0.0],
                   average_precision_score(fault, s, sample_weight=w), brier_score_loss(fault, s, sample_weight=w)]  # fmt: skip
    T = pd.DataFrame(rows, index=["loss 2", "loss 5", "loss 10", "drift 10", "stuck", "avg precision", "Brier"]).T
    iso, raw = np.zeros(len(B)), P["as it is"][t]
    for tr, te in GroupKFold(6).split(B, groups=B.truck.str.split("_").str[0]):
        iso[te] = IsotonicRegression(out_of_bounds="clip").fit(raw[tr], fault[tr], sample_weight=w[tr]).predict(raw[te])
    prec, rec, _ = precision_recall_curve(fault, raw, sample_weight=w)
    S = sizes.assign(error=(sizes.said - sizes["size"]).abs(), inside=lambda d: d.said.sub(d["size"]).abs() <= d.half)
    G = S.groupby("size").agg(
        said=("said", "median"), error=("error", "median"), inside=("inside", "mean"), trucks=("truck", "size")
    )
    text = "\n".join(
        [
            "Tried on 73 development trucks, whole engine families left out. These are ideas, not results of NOxPrint.",
            "",
            "Checks flagged % when every version has its own limit for 5% healthy checks",
            T.round(3).to_string(),
            "",
            f"Calibration of the present score: Brier {brier_score_loss(fault, raw, sample_weight=w):.4f}, after isotonic regression on other families {brier_score_loss(fault, iso, sample_weight=w):.4f}",
            "Precision at recall: "
            + ", ".join(
                f"{100 * r:.0f}% -> {100 * prec[np.flatnonzero(rec >= r)[-1]]:.1f}%" for r in (0.5, 0.7, 0.8, 0.9, 0.95)
            )
            + " (every fault type as common as no fault)",
            "",
            f"Size of a catalyst loss in points, one answer per truck. Conformal half width {S.half.mean():.1f} points, aimed at 90%",
            G.round(2).to_string(),
        ]
    )
    open("experiments/next_model.txt", "w", encoding="utf-8").write(text + "\n")
    print(text)
