"""Does asking 'has it stayed high?' help? Both rivals get the same persistence step. 2018 development set only."""

import io
import contextlib

with contextlib.redirect_stdout(io.StringIO()):
    from compare import FAULTS, lg, limit, load, np, pd, rng
T = load("flag")
names = list(T)
FAULTS = {g: FAULTS[g] for g in ("healthy", "x2", "x3", "x5", "leak2%", "leak5%", "leak10%")}


def roll(v, n, q):
    if n == 1:
        return v
    return np.quantile(np.lib.stride_tricks.sliding_window_view(v, n), q, axis=1)


S = {
    "fixed limit": lambda r, m: lg(m),
    "own shift": lambda r, m: lg(m) - np.median(lg(r)),
    "own z": lambda r, m: (lg(m) - np.median(lg(r))) / max(1.4826 * np.median(abs(lg(r) - np.median(lg(r)))), 0.2),
}
rows = []
for n, q in ((1, 0.5), (5, 0), (15, 0.5), (15, 0.25), (30, 0.5), (30, 0.25), (45, 0.5), (45, 0.25), (60, 0.25)):
    U = {t: (a, b) for t, (a, b) in T.items() if min(len(a), len(b)) >= n + 10}
    R = {}
    for s, f in S.items():

        def g(a, m):
            return roll(f(a, m), n, q)

        H = {t: g(a, b) for t, (a, b) in U.items()}
        R[s] = pd.DataFrame(
            {
                t: {k: (g(a, h(b)) > limit([H[o] for o in U if o != t])).mean() * 100 for k, h in FAULTS.items()}
                for t, (a, b) in U.items()
            }
        )
        e = {}
        if s != "fixed limit":
            for k in ("x3", "leak5%"):
                d = (R[s] - R["fixed limit"]).loc[k].to_numpy()
                b = d[rng.integers(len(d), size=(2000, len(d)))].mean(axis=1)
                e[f"gain {k}"] = (
                    f"{d.mean():+.0f} [{np.quantile(b, 0.025):+.0f},{np.quantile(b, 0.975):+.0f}] {np.mean(d >= 0) * 100:.0f}%"
                )
        rows.append(
            {"windows": n, "quantile": q, "trucks": len(U), "method": s, **R[s].mean(axis=1).round(0).astype(int), **e}
        )
print(pd.DataFrame(rows).fillna("").to_string(index=False))
# where do healthy flags come from?
z = {t: roll(S["own z"](a, b), 30, 0.25) for t, (a, b) in T.items() if min(len(a), len(b)) >= 40}
L = limit(list(z.values()))
f = pd.Series({t: (v > L).mean() * 100 for t, v in z.items()}).sort_values(ascending=False)
print("healthy flags come from:", f[f > 0].round(0).to_dict())
for t in f.index[:4]:
    a, b = T[t]
    print(
        t,
        "own normal",
        np.quantile(a, [0.25, 0.5, 0.75]).round(2),
        "second half",
        np.quantile(b, [0.25, 0.5, 0.75]).round(2),
        "n",
        len(b),
    )
