"""Does the Cold-Start Key help? Same held-out-family test with and without its features (development years only)."""

import sys, warnings

warnings.filterwarnings("ignore")
import numpy as np, pandas as pd

sys.path[:0] = ["src", "experiments"]
import ml, sealed
from noxprint import features as X
from sklearn.model_selection import GroupKFold

if __name__ == "__main__":
    A = pd.read_parquet("data/cache/train.parquet")
    fam = A.truck.str.split("_").str[0]
    y = A.kind.map({c: i for i, c in enumerate(X.CLASSES)})
    S = {}
    for name, drop in {"ML": [], "ML without Cold-Start Key": ["loss_med", "loss_lo", "loss_slope", "ref"]}.items():
        c = [k for k in sealed.COLS if k not in drop]
        P = np.zeros(len(A))
        for tr, te in GroupKFold(6).split(A, groups=fam):
            tr = tr[::3]
            P[te] = (
                1
                - ml.model()
                .fit(A[c].iloc[tr], y.iloc[tr], sample_weight=ml.weights(A).iloc[tr])
                .predict_proba(A[c].iloc[te])[:, 0]
            )
        S[name] = pd.Series(P)[~A.extra.to_numpy()].reset_index(drop=True)
    B = A[~A.extra].reset_index(drop=True)
    print(
        ml.detect(B, {**S, "own normal": B.own, "fixed limit": B.fixed})
        .groupby(level=[0, 1])
        .mean()
        .round(0)
        .to_string()
    )
