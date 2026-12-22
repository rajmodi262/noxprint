"""Do the training choices matter? Seeds, tree size, early stopping, number of trucks, and random forest against the chosen model truck by truck.
Development trucks only, engine families held out. Then two facts about the sealed trucks with the frozen model. Writes sensitivity.txt"""

import json
import sys

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, "experiments")
sys.path.insert(0, "src")
import ml
import sealed
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupKFold

if __name__ == "__main__":
    A = pd.read_parquet("data/cache/train.parquet")
    fam = A.truck.str.split("_").str[0]
    y = A.kind.map({c: i for i, c in enumerate(ml.X.CLASSES)}).to_numpy()
    W = ml.weights(A).to_numpy()
    Xs = A[sealed.COLS].fillna(0).to_numpy()
    keep = (~A.extra).to_numpy()
    B = A[keep].reset_index(drop=True)
    names = np.random.default_rng(0).permutation(A.truck.unique())

    def cv(make, share=1.0):
        P, few = np.zeros(len(A)), A.truck.isin(names[: round(len(names) * share)]).to_numpy()
        for tr, te in GroupKFold(6).split(Xs, groups=fam):
            tr = tr[few[tr]][::3]
            P[te] = 1 - make().fit(Xs[tr], y[tr], sample_weight=W[tr]).predict_proba(Xs[te])[:, 0]
        return pd.Series(P[keep])

    def gb(**k):
        return lambda: ml.model().set_params(**k)

    S = (
        {"chosen, seed 0": cv(gb())}
        | {f"seed {i}": cv(gb(random_state=i)) for i in (1, 2, 3, 4)}
        | {f"{n} leaves": cv(gb(max_leaf_nodes=n)) for n in (6, 31)}
        | {"no early stopping": cv(gb(early_stopping=False))}
    )
    S |= {f"{s:.0%} of the training trucks": cv(gb(), s) for s in (0.25, 0.5, 0.75)} | {
        "random forest": cv(lambda: RandomForestClassifier(100, min_samples_leaf=20, n_jobs=6, random_state=0))
    }
    D = ml.detect(B, S)
    text = (
        "% of checks flagged, each at 5% false flags, engine families held out\n"
        + D.groupby(level=[0, 1]).mean().round(1).T.to_string()
    )
    rng = np.random.default_rng(0)
    for k in (("less NOx removed", 5.0), ("less NOx removed", 10.0), ("sensor drift", 10.0), ("sensor stuck", 0.0)):
        q = (D["random forest"] - D["chosen, seed 0"]).loc[k].to_numpy()
        b = q[rng.integers(len(q), size=(5000, len(q)))].mean(1)
        text += f"\nRandom forest minus chosen, {k[0]} {k[1]:g}: {q.mean():+.1f} points, 95% range [{np.quantile(b, 0.025):+.1f}, {np.quantile(b, 0.975):+.1f}]"
    A = pd.read_parquet("data/cache/sealed.parquet")
    F = json.load(open("models/frozen.json"))
    P = joblib.load("models/noxprint.joblib").predict_proba(A[F["columns"]])
    on = 1 - P[:, 0] > F["limits"]["ML"]
    T = (
        pd.DataFrame(P[on][:, 1:], columns=ml.X.CLASSES[1:])
        .assign(truck=A.truck[on].to_numpy(), kind=A.kind[on].to_numpy(), size=A["size"][on].to_numpy())
        .groupby(["kind", "size", "truck"])
        .sum()
    )
    said = T.idxmax(axis=1).reset_index(name="said")
    said["right"] = said.said == said.kind
    text += (
        "\n\nSealed trucks: right name for the whole trip, among trips with an alarm, %\n"
        + said[said.kind != "healthy"]
        .groupby(["kind", "size"])
        .right.agg(["mean", "size"])
        .assign(mean=lambda t: (t["mean"] * 100).round(0))
        .to_string()
    )
    R = pd.DataFrame(
        {
            "flagged": on,
            "truck": A.truck,
            "kind": A.kind,
            "size": A["size"],
            "year": A.truck.str[0].map({"G": 2016, "H": 2017, "J": 2018}),
        }
    )
    text += (
        "\n\nSealed trucks by engine model year, % flagged\n"
        + (R.groupby(["kind", "size", "year", "truck"]).flagged.mean() * 100)
        .groupby(level=[0, 1, 2])
        .mean()
        .round(0)
        .unstack()
        .to_string()
        + "\nTrucks: "
        + str(R.groupby("year").truck.nunique().to_dict())
    )
    open("experiments/sensitivity.txt", "w").write(text)
    print(text)
