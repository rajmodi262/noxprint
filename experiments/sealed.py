"""python sealed.py freeze | test. Trains and freezes on 2018 + 2016, then tests once on the sealed 2019 + 2021 files."""
import sys, json, datetime, hashlib, os, warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, joblib
sys.path[:0] = ["src", "experiments"]
import ml; from noxprint import features as X, method as M
from sklearn.model_selection import GroupKFold
COLS = [c for c in X.NAMES if c != "follow"]   # simulated losses track CO2 too neatly, so this one is left out
RULES = {"1 gain": "less NOx removed, 5 points: ML minus fixed limit >= 10 points and 95% range above 0", "2 trucks": "ML not worse than fixed limit on >= 60% of trucks",
         "3 false flags": "healthy windows flagged at the frozen limit <= 10% on average", "4 type": "correct fault type among flagged windows, average of 3 types >= 70%"}
MODEL, META = "models/noxprint.joblib", "models/frozen.json"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
per_truck = lambda s, A: [g.to_numpy() for _, g in s[A.kind == "healthy"].groupby(A.truck[A.kind == "healthy"])]

def main():
    if sys.argv[1] == "freeze":
        assert not os.path.exists(META), "already frozen"
        A = pd.read_parquet("data/cache/train.parquet"); fam = A.truck.str.split("_").str[0]; y = A.kind.map({c: i for i, c in enumerate(X.CLASSES)}); P = np.zeros(len(A))
        for tr, te in GroupKFold(6).split(A, groups=fam):
            tr = tr[::3]; P[te] = 1 - ml.model().fit(A[COLS].iloc[tr], y.iloc[tr], sample_weight=ml.weights(A).iloc[tr]).predict_proba(A[COLS].iloc[te])[:, 0]
        L = {"ML": M.flag_limit(per_truck(pd.Series(P), A)), "own normal": M.flag_limit(per_truck(A.own, A)), "fixed limit": M.flag_limit(per_truck(A.fixed, A))}
        os.makedirs("models", exist_ok=True)
        joblib.dump(ml.model().fit(A[COLS].iloc[::3], y.iloc[::3], sample_weight=ml.weights(A).iloc[::3]), MODEL, compress=3)
        json.dump({"frozen_at": datetime.datetime.now().isoformat(timespec="seconds"), "trained_on": f"2018 + 2016, {A.truck.nunique()} trucks", "columns": COLS, "limits": L, "rules": RULES,
                   "sha256": {p: sha(p) for p in (MODEL, "src/noxprint/features.py", "src/noxprint/method.py", "src/noxprint/coldkey.py")}}, open(META, "w"), indent=1)
        print(open(META).read()); sys.exit()

    F = json.load(open(META)); changed = [p for p, h in F["sha256"].items() if sha(p) != h]; assert not changed, changed
    ml.build(("sealed",), "data/cache/sealed.parquet", train=False)
    A = pd.read_parquet("data/cache/sealed.parquet"); P = joblib.load(MODEL).predict_proba(A[F["columns"]]); s = pd.Series(1 - P[:, 0])
    S = {"ML": s, "own normal": A.own, "fixed limit": A.fixed}
    print("frozen", F["frozen_at"], "|", A.truck.nunique(), "trucks,", A.truck.str.split("_").str[0].nunique(), "engine families")
    fr = pd.DataFrame({n: (v > F["limits"][n]).groupby([A.kind, A["size"], A.truck]).mean().mul(100) for n, v in S.items()})
    print("\nA. frozen limits, % flagged\n", fr.groupby(level=[0, 1]).mean().round(0).to_string())
    eq = ml.detect(A, S); print("\nB. every method at 5% healthy flags on these trucks\n", eq.groupby(level=[0, 1]).mean().round(0).to_string())
    rng = np.random.default_rng(0)
    def gap(D, k, rival):
        q = (D["ML"] - D[rival]).loc[k].to_numpy(); b = q[rng.integers(len(q), size=(5000, len(q)))].mean(1); return q.mean(), *np.quantile(b, [.025, .975]), (q >= 0).mean() * 100
    K = ("less NOx removed", 5.0)
    for r in ("fixed limit", "own normal"):
        for n, D in (("frozen", fr), ("equal", eq)): print(f"ML minus {r} ({n} limits): %+.0f points [%+.0f, %+.0f], not worse on %.0f%% of trucks" % gap(D, K, r))
    T = pd.Series(np.array(X.CLASSES)[1:][P[:, 1:].argmax(1)]); fl = (s > F["limits"]["ML"]) & (A.kind != "healthy")
    C = pd.crosstab(A.kind[fl], T[fl], normalize="index") * 100; print("\nfault type among flagged windows, %\n", C.round(0).to_string())
    g = gap(eq, K, "fixed limit"); h = fr["ML"].loc["healthy"].mean(); t = np.mean([C.loc[c, c] if c in C else 0 for c in C.index])
    print("\nRULES  1:", g[0] >= 10 and g[1] > 0, " 2:", g[3] >= 60, " 3:", h <= 10, f"({h:.1f}%)", " 4:", t >= 70, f"({t:.0f}%)")

if __name__ == "__main__":
    main()
