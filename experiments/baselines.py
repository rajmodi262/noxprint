"""Is the chosen model worth it? Other models on the same held-out engine families, development years only. Writes baselines.txt"""

import sys, time, warnings

warnings.filterwarnings("ignore")
import numpy as np, pandas as pd

sys.path[:0] = ["src", "experiments"]
import ml, sealed
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier

if __name__ == "__main__":
    A = pd.read_parquet("data/cache/train.parquet")
    fam = A.truck.str.split("_").str[0]
    y = (A.kind.map({c: i for i, c in enumerate(ml.X.CLASSES)})).to_numpy()
    W = ml.weights(A).to_numpy()
    S, T = {}, {}
    make = {
        "gradient boosting (chosen)": ml.model,
        "logistic regression": lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=300)),
        "one decision tree": lambda: DecisionTreeClassifier(max_depth=6, min_samples_leaf=60, random_state=0),
        "random forest": lambda: RandomForestClassifier(100, min_samples_leaf=20, n_jobs=6, random_state=0),
        "chosen, without the repeated-reading features": ml.model,
        "isolation forest (no fault examples)": lambda: IsolationForest(n_estimators=100, random_state=0, n_jobs=6),
    }
    for n, f in make.items():
        P = np.zeros(len(A))
        t = time.perf_counter()
        Xs = A[[c for c in sealed.COLS if not ("without" in n and c.startswith("same"))]].fillna(0).to_numpy()
        for tr, te in GroupKFold(6).split(Xs, groups=fam):
            tr = tr[::3]
            m = f()
            if "isolation" in n:
                P[te] = -m.fit(Xs[tr][y[tr] == 0]).score_samples(Xs[te])
            elif "logistic" in n:
                P[te] = 1 - m.fit(Xs[tr], y[tr], logisticregression__sample_weight=W[tr]).predict_proba(Xs[te])[:, 0]
            else:
                P[te] = 1 - m.fit(Xs[tr], y[tr], sample_weight=W[tr]).predict_proba(Xs[te])[:, 0]
        S[n] = pd.Series(P)[~A.extra.to_numpy()].reset_index(drop=True)
        T[n] = time.perf_counter() - t
    B = A[~A.extra].reset_index(drop=True)
    R = ml.detect(B, {**S, "own normal only": B.own, "fixed limit": B.fixed}).groupby(level=[0, 1]).mean().round(0).T
    text = (
        "% of checks flagged with every method at 5% false flags. Engine families held out, 2016 + 2018 trucks.\n"
        + R.to_string()
        + "\n\nSeconds for 6 trainings\n"
        + pd.Series(T).round(1).to_string()
    )
    open("experiments/baselines.txt", "w").write(text)
    print(text)
