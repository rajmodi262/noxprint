"""Is the model reading the fault, or the way the fault was added? Fit with suspicious features removed."""

import sys, warnings

warnings.filterwarnings("ignore")
import numpy as np, pandas as pd

sys.path[:0] = ["src", "experiments"]
import ml
from noxprint import features as X
from sklearn.model_selection import GroupKFold

A = pd.read_parquet("data/cache/train.parquet")
fam = A.truck.str.split("_").str[0]
y = A.kind.map({c: i for i, c in enumerate(X.CLASSES)})
print(
    "median of 'same_med' / 'same_max' by class\n",
    A[~A.extra].groupby(["kind", "size"])[["same_med", "same_max"]].median().round(3).to_string(),
)
S = {}
for name, drop in {
    "all": [],
    "no same": ["same_max", "same_med"],
    "no same, follow": ["same_max", "same_med", "follow"],
    "no same, follow, floor": ["same_max", "same_med", "follow", "floor", "floor_own", "floor_slope"],
}.items():
    cols = [c for c in X.NAMES if c not in drop]
    P = np.zeros(len(A))
    for tr, te in GroupKFold(6).split(A, groups=fam):
        tr = tr[::3]
        P[te] = (
            1
            - ml.model()
            .fit(A[cols].iloc[tr], y.iloc[tr], sample_weight=ml.weights(A).iloc[tr])
            .predict_proba(A[cols].iloc[te])[:, 0]
        )
    S[name] = pd.Series(P)[~A.extra.to_numpy()].reset_index(drop=True)
B = A[~A.extra].reset_index(drop=True)
print(
    "\nflagged % at 5% healthy flags\n",
    ml.detect(B, {**S, "own normal": B.own, "fixed limit": B.fixed}).groupby(level=[0, 1]).mean().round(0).to_string(),
)
