"""Can NOxPrint say what the next half hour will look like? Chosen on 2016 + 2018 trucks, then checked once on the 2019 + 2021 trucks.
Target: median of log NOx per CO2 over the NEXT 30 windows (adjacent windows share raw samples; archived v1.3 protocol). Writes forecast_v13_replay.txt"""

import glob
import os
import sys

import numpy as np
import pandas as pd
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, "src")
from noxprint import method as M, coldkey as K, features as X

H = (30, 60)
CASES = [("healthy", 0), ("less NOx removed", 10), ("sensor drift", 10), ("sensor drift", 30)]


def one(job):
    name, files, group = job
    d = pd.concat([pd.read_parquet(p) for p in files], ignore_index=True)
    ref, _ = K.reference(d)
    w = X.window_table(d)
    if len(w) < 2 * M.MIN_WINDOWS + 5:
        return []
    h = len(w) // 2
    normal, rest = w.iloc[:h], int(w.start_row.iloc[h + 5])
    part = d.iloc[rest:].reset_index(drop=True)
    out = []
    own = np.median(M.log_ratio(normal.ratio))
    for kind, size in CASES:
        now = X.window_table(X.inject(part, kind, size, ref))
        v = np.r_[M.log_ratio(normal.ratio)[-60:], M.log_ratio(now.ratio)]
        n = len(normal.ratio[-60:]) if len(normal) >= 60 else len(normal)

        def med(a, b):
            return np.median(v[a:b])

        for t in range(n + 10, len(v) - max(H), 5):
            if t < 60:
                continue
            a, b = med(t - 30, t), med(t - 60, t - 30)
            last10 = med(t - 10, t)
            x = np.arange(60) - 29.5
            slope = x @ v[t - 60 : t] / (x @ x)
            out.append(
                dict(
                    group=group,
                    truck=name,
                    kind=f"{kind} {size}" if size else kind,
                    t=t,
                    own=own,
                    last=a,
                    last10=last10,
                    before=b,
                    slope=slope,
                    spread=np.std(v[t - 30 : t]),
                    **{f"y{q}": med(t + q - 30, t + q) for q in H},
                )
            )
    return out


def methods(D, q, W=None):
    step = q - 0  # windows between the middle of the known and the predicted half hour
    P = {
        "same as last half hour": D["last"],
        "truck's own normal": D.own,
        "straight trend": D["last"] + D.slope * step,
        "half trend": D["last"] + 0.5 * (D["last"] - D.before) * step / 30,
    }
    if W is not None:
        P["learned mix"] = pd.Series(np.column_stack([np.ones(len(D)), D[COL]]) @ W[q][0], D.index)
        P["learned change"] = D["last"] + changes(D) @ W[q][1]
    return P


def changes(D):
    return np.column_stack([D.last10 - D["last"], D["last"] - D.before, D.slope * 30, D.own - D["last"]])


COL = ["own", "last", "last10", "before", "slope", "spread"]

if __name__ == "__main__":
    G = {}
    for y in (2016, 2018, "sealed"):
        for p in sorted(glob.glob(f"data/cache/{y}/*.parquet")):
            G.setdefault((os.path.basename(p).split("__")[0], "test" if y == "sealed" else "dev"), []).append(p)
    with ProcessPoolExecutor(6) as ex:
        D = pd.DataFrame(
            [
                r
                for x in ex.map(one, [(k[0], v, k[1]) for k, v in G.items() if k[0] != "GCEXH0408BAP_229"], chunksize=4)
                for r in x
            ]
        )
    D["w"] = 1 / D.groupby(["group", "truck", "kind"]).kind.transform("size")
    dev, test = D[D.group == "dev"], D[D.group == "test"]
    W = {}
    text = f"{dev.truck.nunique()} trucks to choose on, {test.truck.nunique()} trucks to check on\n"

    def solve(Z, y, w, ridge):
        r = np.sqrt(w)[:, None]
        return np.linalg.solve((Z * r).T @ (Z * r) + np.diag(ridge), (Z * r).T @ (r[:, 0] * y))

    def least_absolute(Z, y, w):  # re-weighted least squares: rare jumps must not steer the forecast
        b = solve(Z, y, w, [1.0] * Z.shape[1])
        for _ in range(30):
            b = solve(Z, y, w / np.maximum(abs(y - Z @ b), 0.02), [1.0] * Z.shape[1])
        return b

    def fit(T, q):
        y, w = T[f"y{q}"].to_numpy(), T.w.to_numpy()
        half = w * np.where(T.kind == "healthy", 3, 1)
        return solve(np.column_stack([np.ones(len(T)), T[COL]]), y, w, [0] + [1.0] * len(COL)), least_absolute(
            changes(T), y - T["last"].to_numpy(), half
        )  # normal trips count as much as all faults

    for q in H:
        W[q] = fit(dev, q)
    cv = {(q, m): pd.Series(0.0, dev.index) for q in H for m in ("learned mix", "learned change")}
    f = dev.truck.str.split("_").str[0]
    for g in f.unique():
        for q in H:
            P = methods(dev[f == g], q, {q: fit(dev[f != g], q)})
            for m in ("learned mix", "learned change"):
                cv[q, m][f == g] = P[m]
    for q in H:
        E = {}
        for n, p in methods(dev, q, W).items():
            E[("dev", n)] = (
                (abs(cv.get((q, n), p) - dev[f"y{q}"])).groupby([dev.kind, dev.truck]).mean().groupby(level=0).mean()
            )
        for n, p in methods(test, q, W).items():
            E[("test", n)] = (abs(p - test[f"y{q}"])).groupby([test.kind, test.truck]).mean().groupby(level=0).mean()
        R = pd.DataFrame(E).T
        R["faults"] = R.drop(columns="healthy").mean(axis=1)
        e = abs(cv[q, "learned change"] - dev[f"y{q}"])
        o = np.argsort(e.to_numpy())
        c = np.cumsum(dev.w.to_numpy()[o]) / dev.w.sum()
        band = float(e.to_numpy()[o][np.searchsorted(c, 0.8)])
        ok = abs(methods(test, q, W)["learned change"] - test[f"y{q}"]) <= band
        text += f"\nMean absolute error in log units, {q} minutes of driving ahead (0.10 is about 10%)\n{R.round(3).to_string()}\n80% band from dev: +-{band:.3f}; it holds {100 * (ok * test.w).sum() / test.w.sum():.0f}% of the test trucks' values. Weights of 'learned change' {W[q][1].round(4).tolist()} for (last 10 min - last 30, last 30 - the 30 before, trend, own normal - last 30)\n"
    open("experiments/forecast_v13_replay.txt", "w").write(text)
    print(text)
