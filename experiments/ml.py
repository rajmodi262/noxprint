"""Train on 2018 + 2016 with whole engine families held out. python ml.py build | cv"""

import glob, os, sys, zlib, warnings

warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, "src")
from noxprint import method as M, features as X, coldkey as K

TEST = [
    ("healthy", 0),
    ("less NOx removed", 2),
    ("less NOx removed", 5),
    ("less NOx removed", 10),
    ("sensor drift", 10),
    ("sensor drift", 30),
    ("sensor stuck", 0),
]


def one(job):
    name, files, train = job
    P = [pd.read_parquet(p) for p in files]
    d = pd.concat(P, ignore_index=True)
    ref, has = K.reference(d)
    w = X.window_table(d)
    if len(w) < 2 * M.MIN_WINDOWS + 5:
        return []
    h = len(w) // 2
    normal, rest = w.iloc[:h], int(w.start_row.iloc[h + 5])
    part = d.iloc[rest:].reset_index(drop=True)
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    jobs = [(k, s, False) for k, s in TEST]
    if train:
        jobs += (
            [("less NOx removed", s, True) for s in rng.uniform(1.5, 15, 3)]
            + [("sensor drift", s, True) for s in np.exp(rng.uniform(np.log(5), np.log(60), 3))]
            + [("sensor stuck", 0, True)]
        )
    out = []
    for kind, size, extra in jobs:
        now = X.window_table(X.inject(part, kind, size, ref, int(rng.integers(0, 600)) if extra else 0))
        if len(now) < M.MIN_WINDOWS:
            continue
        F = X.patterns(normal, now, ref)
        out.append(
            pd.DataFrame(F, columns=X.NAMES).assign(
                truck=name,
                kind=kind,
                size=float(size),
                extra=extra,
                has_ref=has,
                fixed=M.fixed_score(now.ratio),
                own=M.own_score(normal.ratio, now.ratio),
            )
        )
    return out


def build(years, target, train=True):
    G, REPEATS = {}, {"GCEXH0408BAP_229"}  # EPA's sheet for 229 is a copy of 228, see duplicates.py
    for y in years:
        for p in sorted(glob.glob(f"data/cache/{y}/*.parquet")):
            G.setdefault(os.path.basename(p).split("__")[0], []).append(p)
    G = {k: v for k, v in G.items() if k not in REPEATS}
    with ProcessPoolExecutor(4) as ex:
        parts = [f for r in ex.map(one, [(k, v, train) for k, v in G.items()], chunksize=4) for f in r]
    A = pd.concat(parts, ignore_index=True)
    A.to_parquet(target)
    print(target, A.shape, A.truck.nunique(), "trucks of", len(G))


def weights(A):
    return 1 / A.groupby(["truck", "kind"]).kind.transform("size")


def model():
    from sklearn.ensemble import HistGradientBoostingClassifier as H

    return H(
        max_iter=150, learning_rate=0.06, max_leaf_nodes=12, min_samples_leaf=60, l2_regularization=5, random_state=0
    )


def detect(A, scores):
    """Each method gets its own limit giving 5% healthy flags averaged over trucks. Returns mean % flagged per truck."""
    rows = {}
    for n, s in scores.items():
        ok = A.kind == "healthy"
        L = M.flag_limit([g.to_numpy() for _, g in s[ok].groupby(A.truck[ok])])
        rows[n] = (s > L).groupby([A.kind, A["size"], A.truck]).mean().mul(100)
    return pd.DataFrame(rows)


def report(A, scores, pred):
    D = detect(A, scores)
    print("\nflagged %, every method at 5% healthy flags\n", D.groupby(level=[0, 1]).mean().round(0).to_string())
    rng = np.random.default_rng(0)
    for k in [("less NOx removed", 5.0), ("sensor drift", 30.0)]:
        q = (D["ML"] - D["fixed limit"]).loc[k].to_numpy()
        b = q[rng.integers(len(q), size=(4000, len(q)))].mean(1)
        print(
            k,
            f"ML minus fixed {q.mean():+.0f} points [{np.quantile(b, 0.025):+.0f},{np.quantile(b, 0.975):+.0f}], not worse on {(q >= 0).mean() * 100:.0f}% of {len(q)} trucks",
        )
    C = pd.crosstab([A.kind, A["size"]], pred, values=weights(A), aggfunc="sum")
    print(
        "\ntype given by the model, % (trucks equal)\n", (C.div(C.sum(1), axis=0) * 100).round(0).fillna(0).to_string()
    )


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build((2018, 2016), "data/cache/train.parquet")
        sys.exit()
    from sklearn.model_selection import GroupKFold

    A = pd.read_parquet("data/cache/train.parquet")
    fam = A.truck.str.split("_").str[0]
    P = np.zeros((len(A), 4))
    y = A.kind.map({c: i for i, c in enumerate(X.CLASSES)})
    for tr, te in GroupKFold(6).split(A, groups=fam):
        tr = tr[::3]
        P[te] = (
            model()
            .fit(A[X.NAMES].iloc[tr], y.iloc[tr], sample_weight=weights(A).iloc[tr])
            .predict_proba(A[X.NAMES].iloc[te])
        )
    t = ~A.extra
    B = A[t].reset_index(drop=True)
    Q = P[t]
    print(B.truck.nunique(), "trucks;", fam.nunique(), "engine families, each tested only when left out")
    report(
        B,
        {"ML": pd.Series(1 - Q[:, 0]), "own normal": B.own, "fixed limit": B.fixed},
        pd.Series(np.array(X.CLASSES)[Q.argmax(1)], name="model says"),
    )
