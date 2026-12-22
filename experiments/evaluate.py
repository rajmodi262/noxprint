"""python evaluate.py freeze | final. 'freeze' learns limits on 2018. 'final' applies them once to 2016."""

import glob
import json
import os
import sys
import datetime
import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from noxprint import method as M
from noxprint.loader import runs

FROZEN = "experiments/frozen.json"
E_OUT = 6.0  # assumed g NOx per kg CO2 before the catalyst; only sets the size of the simulated leak
FAULTS = {
    "healthy": lambda m: m,
    **{f"x{k}": (lambda m, k=k: m * k) for k in (2, 3, 5, 10)},
    **{f"leak {p}%": (lambda m, p=p: m + p / 100 * E_OUT) for p in (2, 3, 5, 10)},
}


def trucks(year):
    T = {}
    for p in sorted(glob.glob(f"data/cache/{year}/*.parquet")):
        d = pd.read_parquet(p)
        T.setdefault(os.path.basename(p).split("__")[0], []).append(M.windows(d, M.usable(d)).ratio.to_numpy())
    T = {k: M.halves(np.concatenate(v)) for k, v in T.items()}
    good = {k: v for k, v in T.items() if min(map(len, v)) >= M.MIN_WINDOWS}
    return good, {k: tuple(map(len, v)) for k, v in T.items() if k not in good}


if sys.argv[1] == "freeze":
    T, _ = trucks(2018)
    json.dump(
        {
            "frozen_at": datetime.datetime.now().isoformat(timespec="seconds"),
            "learned_on": f"2018 set, {len(T)} trucks",
            "own_limit": M.flag_limit([M.own_score(a, b) for a, b in T.values()]),
            "fixed_limit": M.flag_limit([M.fixed_score(b) for a, b in T.values()]),
            "window": M.WINDOW,
            "step": M.STEP,
            "persist": M.PERSIST,
            "offset": M.OFFSET,
            "pass_rules": [
                "own minus fixed at x3 >= 10 points",
                "own >= fixed at x3 on >= 60% of trucks",
                "healthy alarms per truck <= 1",
            ],
        },
        open(FROZEN, "w"),
        indent=1,
    )
    print(open(FROZEN).read())
    sys.exit()

F = json.load(open(FROZEN))
T, short = trucks(2016)
print("frozen", F["frozen_at"], "|", len(T), "trucks judged | not enough data:", short)


def result(lo, lf):
    own = pd.DataFrame(
        {t: {g: (M.own_score(a, h(b)) > lo).mean() * 100 for g, h in FAULTS.items()} for t, (a, b) in T.items()}
    )
    fix = pd.DataFrame(
        {t: {g: (M.fixed_score(h(b)) > lf).mean() * 100 for g, h in FAULTS.items()} for t, (a, b) in T.items()}
    )
    rng = np.random.default_rng(0)
    rows = []
    for g in FAULTS:
        q = (own - fix).loc[g].to_numpy()
        b = q[rng.integers(len(q), size=(5000, len(q)))].mean(axis=1)
        rows.append(
            [g, own.loc[g].mean(), fix.loc[g].mean(), q.mean(), *np.quantile(b, [0.025, 0.975]), (q >= 0).mean() * 100]
        )
    return (
        own,
        fix,
        pd.DataFrame(rows, columns=["fault", "own %", "fixed %", "gain", "low", "high", "not worse on % trucks"])
        .round(0)
        .set_index("fault"),
    )


own, fix, R = result(F["own_limit"], F["fixed_limit"])
print("\nA. limits frozen on 2018\n", R.to_string())
print(
    "\nB. both limits set to 5% false flags on these same trucks\n",
    result(
        M.flag_limit([M.own_score(*v) for v in T.values()]), M.flag_limit([M.fixed_score(v[1]) for v in T.values()])
    )[2].to_string(),
)
n = {t: len(runs(M.own_score(a, b) > F["own_limit"], 1)) for t, (a, b) in T.items()}
x = R.loc["x3"]
print(
    "\nhealthy alarms per truck: mean %.2f, trucks with any %d of %d"
    % (np.mean(list(n.values())), sum(v > 0 for v in n.values()), len(n))
)
print(
    "PASS RULES:",
    "gain",
    x.gain >= 10,
    "| trucks",
    x["not worse on % trucks"] >= 60,
    "| alarms",
    np.mean(list(n.values())) <= 1,
)
print(
    "\nper truck, x3 and healthy\n",
    pd.DataFrame(
        {
            "own x3": own.loc["x3"],
            "fixed x3": fix.loc["x3"],
            "own healthy": own.loc["healthy"],
            "fixed healthy": fix.loc["healthy"],
            "normal ratio": {t: np.median(a) for t, (a, b) in T.items()},
        }
    )
    .round(2)
    .to_string(),
)
