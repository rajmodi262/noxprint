"""What happens to the frozen model when the recording is worse than EPA's? A later look at opened trips: it changes no model
and no published result. Also gives the uncertainty of every small test. Writes robustness.txt"""

import glob, os, sys, warnings

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from scipy.stats import binomtest

sys.path[:0] = ["src", "experiments"]
from noxprint import analyse

HARM = {
    "as recorded": lambda d, g: d,
    "10% of NOx readings missing": lambda d, g: d.assign(**{c: d[c].mask(g.random(len(d)) < 0.1) for c in ["nox_ppm"]}),
    "40% of NOx readings missing": lambda d, g: d.assign(nox_ppm=d.nox_ppm.mask(g.random(len(d)) < 0.4)),
    "NOx noise of 2 ppm": lambda d, g: shift(d, g.normal(0, 2, len(d))),
    "NOx noise of 10 ppm": lambda d, g: shift(d, g.normal(0, 10, len(d))),
    "NOx sensor reads 5 ppm too high all trip": lambda d, g: shift(d, 5),
    "NOx sensor reads 20% too low all trip": lambda d, g: d.assign(nox_ppm=d.nox_ppm * 0.8, nox_gs=d.nox_gs * 0.8),
    "CO2 flow reads 20% too high all trip": lambda d, g: d.assign(co2_gs=d.co2_gs * 1.2, nox_gs=d.nox_gs * 1.2),
    "NOx arrives 10 s late": lambda d, g: d.assign(nox_ppm=d.nox_ppm.shift(10), nox_gs=d.nox_gs.shift(10)),
    "NOx saved only every 5 s and held": lambda d, g: hold(d, 5),
}


def shift(d, ppm):
    per = d.co2_gs / (d.co2_pct.clip(lower=0.2) * 1e4) * 46 / 44
    return d.assign(nox_ppm=d.nox_ppm + ppm, nox_gs=d.nox_gs + ppm * per)


def hold(d, k):
    at = np.arange(len(d)) // k * k
    ppm = d.nox_ppm.to_numpy()[at]
    return shift(d, ppm - d.nox_ppm)


def one(job):
    name, files = job
    d, model, out = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True), analyse.load_model(), []
    for harm, do in HARM.items():
        bad = do(d, np.random.default_rng(0))
        for fault, size in (("healthy", 0), ("less NOx removed", 5), ("less NOx removed", 10)):
            r = analyse.analyse(bad, model, fault, size)
            out.append((name, harm, size, np.nan if r["status"] == "short" else 100 * r["flagged"].mean()))
    return out


SMALL = [
    ("Marine diesel: faults found", 10, 13),
    ("Marine diesel: right part named", 6, 13),
    ("Marine diesel: alarm on a normal part", 2, 13),
    ("Second marine diesel: faults found", 39, 40),
    ("Second marine diesel: right system named", 22, 40),
    ("Second marine diesel: right fault named", 11, 40),
    ("Shortlist, made later: right fault in the answer", 17, 18),
    ("Petrol engine: faults found", 17, 18),
    ("Petrol engine: alarm on a fault-free part", 16, 19),
    ("Recalled engines above the limit", 31, 54),
    ("Other engines above the limit", 1, 41),
    ("Trucks with an alarm and no fault added", 4, 61),
]


def trips_by_truck():
    """The recordings of each sealed truck."""
    keep = set(pd.read_csv("experiments/per_truck.csv").truck)
    trips = defaultdict(list)
    for p in sorted(glob.glob("data/cache/sealed*/*.parquet") + glob.glob("data/cache/20*/*.parquet")):
        n = os.path.basename(p)[:-8].split("__")[-1]
        for k in keep:
            if n == k or n.startswith(k + "_") or k in p:
                trips[k].append(p)
    return trips


if __name__ == "__main__":
    trips = trips_by_truck()
    with ProcessPoolExecutor(4) as pool:
        R = pd.DataFrame(sum(pool.map(one, trips.items()), []), columns=["truck", "harm", "size", "flagged"])
    T = R.groupby(["harm", "size"], sort=False).flagged.mean().unstack().round(0).astype("Int64")
    T["trips judged"] = R[R["size"] == 0].groupby("harm").flagged.count()
    T.columns = ["nothing added %", "5-point loss %", "10-point loss %", "trips judged"]
    T = T.loc[list(HARM)]
    lines = [
        "Checks flagged at the frozen limit, mean of trucks. Trips had been opened before, so this is not a new test.",
        "",
        T.to_string(),
        "",
    ]
    lines += [
        "95% range of each small test (Wilson). Runs on one engine are not independent, so the real range is wider.",
        "",
    ]
    for n, a, b in SMALL:
        c = binomtest(a, b).proportion_ci(method="wilson")
        lines.append(f"{n:52}{a:3} of {b:3} = {100 * a / b:3.0f}%   {100 * c.low:3.0f} to {100 * c.high:3.0f}%")
    open("experiments/robustness.txt", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
