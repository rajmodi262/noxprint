"""Last development step: own normal, strongest fixed limit, and both together with the false alarm budget split."""

import io
import contextlib

with contextlib.redirect_stdout(io.StringIO()):
    from persistence import FAULTS, T, lg, limit, np, pd, roll
FAULTS.update({"x10": lambda m: m * 10, "leak3%": lambda m: m + 0.18})
U = {t: v for t, v in T.items() if min(map(len, v)) >= 40}


def own(a, m):
    return roll(lg(m) - np.median(lg(a)), 30, 0.5)


def fix(a, m):
    return roll(lg(m), 30, 0.25)


def table(budget_own, budget_fix):
    out = {}
    for t, (a, b) in U.items():
        o = [U[k] for k in U if k != t]
        lo = limit([own(*v) for v in o], budget_own) if budget_own else np.inf
        lf = limit([fix(*v) for v in o], budget_fix) if budget_fix else np.inf
        out[t] = {k: ((own(a, h(b)) > lo) | (fix(a, h(b)) > lf)).mean() * 100 for k, h in FAULTS.items()}
        out[t]["any healthy alarm"] = 100.0 * ((own(a, b) > lo) | (fix(a, b) > lf)).any()
    return pd.DataFrame(out)


R = {
    "fixed only": table(0, 0.05),
    "own only": table(0.05, 0),
    "both 2.5+2.5": table(0.025, 0.025),
    "both 4+1": table(0.04, 0.01),
    "both 1+4": table(0.01, 0.04),
}
print(len(U), "trucks")
print(pd.DataFrame({k: v.mean(axis=1) for k, v in R.items()}).T.round(0).to_string())
for n in list(R)[1:]:
    print(
        n,
        {
            k: f"{(R[n] - R['fixed only']).loc[k].mean():+.0f}, not worse {((R[n] - R['fixed only']).loc[k] >= 0).mean() * 100:.0f}%"
            for k in ("x3", "x5", "leak3%", "leak5%")
        },
    )
