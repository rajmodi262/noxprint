"""Development comparison on the 2018 set. Trucks are the samples; the 2016 set is not touched here."""

import glob
import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from noxprint import method as M

E_OUT = 6.0  # assumed g NOx per kg CO2 before the catalyst; only sets the size of the simulated leak
rng = np.random.default_rng(0)


def load(rule):
    T = {}
    for p in sorted(glob.glob("data/cache/2018/*.parquet")):
        d = pd.read_parquet(p, columns=["nox_gs", "co2_gs", "exhaust_c", "zero_check", "regen", "cold"])
        # Same 250 C proxy used by the five-column CSV importer.
        ok = M.usable(d.assign(cold=d.exhaust_c < 250)) if rule == "temp" else M.usable(d)
        w = M.windows(d, ok)
        T.setdefault(os.path.basename(p).split("__")[0], []).append(w.ratio.to_numpy())
    out = {}
    for k, v in T.items():
        m = np.concatenate(v)
        h = len(m) // 2
        if h >= 30:
            out[k] = (m[:h], m[h + 5 :])
    return out


def lg(m):
    return np.log(m + M.OFFSET)


def mad(r):
    return max(1.4826 * np.median(abs(lg(r) - np.median(lg(r)))), 0.2)


METHODS = {
    "fixed limit": lambda r, m: m,
    "own z (v2)": lambda r, m: (lg(m) - np.median(lg(r))) / mad(r),
    "own log shift": lambda r, m: lg(m) - np.median(lg(r)),
    "own difference": lambda r, m: m - np.median(r),
    "own diff to p90": lambda r, m: m - np.quantile(r, 0.9),
    "own log to p90": lambda r, m: lg(m) - np.quantile(lg(r), 0.9),
}
FAULTS = {
    "healthy": lambda m: m,
    **{f"x{k}": (lambda m, k=k: m * k) for k in (2, 3, 5, 10)},
    **{f"leak{p}%": (lambda m, p=p: m + p / 100 * E_OUT) for p in (2, 5, 10)},
}


def limit(parts, rate=0.05):
    """Limit giving the target flag rate averaged over trucks, so long trips do not dominate."""
    v = np.concatenate(parts)
    w = np.concatenate([np.full(len(p), 1 / len(p)) for p in parts])
    o = np.argsort(-v)
    return v[o][np.searchsorted(np.cumsum(w[o]) / len(parts), rate)]


for rule in ("flag", "temp"):
    T = load(rule)
    names = list(T)
    base = pd.Series({k: np.median(a) for k, (a, b) in T.items()})
    print(
        f"\n=== rows kept by {rule}: {len(T)} trucks, {sum(len(a) + len(b) for a, b in T.values())} windows; median ratio by truck q0/25/50/75/100",
        base.quantile([0, 0.25, 0.5, 0.75, 1]).round(2).tolist(),
    )
    R = {}
    for n, f in METHODS.items():
        H = {t: f(a, b) for t, (a, b) in T.items()}
        R[n] = pd.DataFrame(
            {
                t: {g: (f(a, h(b)) > limit([H[o] for o in names if o != t])).mean() * 100 for g, h in FAULTS.items()}
                for t, (a, b) in T.items()
            }
        )
    same = {}
    for n, f in METHODS.items():
        L = limit([f(a, b) for a, b in T.values()])
        same[n] = {g: np.mean([(f(a, h(b)) > L).mean() for a, b in T.values()]) * 100 for g, h in FAULTS.items()}
    print(
        "limit learned on other trucks (honest)\n",
        pd.DataFrame({n: r.mean(axis=1) for n, r in R.items()}).T.round(0).to_string(),
    )
    print("limit forced to exactly 5% false flags for all (equal terms)\n", pd.DataFrame(same).T.round(0).to_string())
    for n in list(METHODS)[1:]:
        s = []
        for g in ("x3", "leak5%"):
            q = (R[n] - R["fixed limit"]).loc[g]
            b = [q.sample(len(q), replace=True, random_state=int(i)).mean() for i in rng.integers(1e9, size=500)]
            s.append(
                f"{g}: {q.mean():+.0f} [{np.quantile(b, 0.025):+.0f},{np.quantile(b, 0.975):+.0f}] not worse on {(q >= 0).mean() * 100:.0f}%"
            )
        print(f"  {n:16} vs fixed, points  ", " | ".join(s))
