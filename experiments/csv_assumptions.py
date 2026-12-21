"""A user's CSV may lack the cold-catalyst flag and NOx in g/s. Do simple replacements give the same answer? 2018 + 2016 trucks."""

import glob, sys, time, warnings

warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, "src")
from noxprint import analyse as A


def one(p):
    m = A.load_model()
    d = pd.read_parquet(p)
    t = time.perf_counter()
    out = {}
    g = d.assign(nox_gs=d.co2_gs * d.nox_ppm / (d.co2_pct.clip(lower=0.2) * 1e4) * 46 / 44)
    for k, f in (("real", ("healthy", 0)), ("5 pts", ("less NOx removed", 5))):
        for n, x in {
            "EPA columns": d,
            "cold<200": d.assign(cold=(d.exhaust_c < 200) * 1.0),
            "cold<250": d.assign(cold=(d.exhaust_c < 250) * 1.0),
            "NOx g/s from ppm": g,
        }.items():
            r = A.analyse(x, m, *f)
            out[(k, n)] = r.get("share", 0.0) if r["status"] != "short" else np.nan
    e = d.co2_gs > 1
    return out, (time.perf_counter() - t) / 8, (d.cold == 1).mean(), float(g.nox_gs[e].sum() / d.nox_gs[e].sum())


if __name__ == "__main__":
    F = sorted(glob.glob("data/cache/201[68]/*.parquet"))
    with ProcessPoolExecutor(4) as ex:
        R = list(ex.map(one, F))
    T = pd.DataFrame([r[0] for r in R])
    print("judged, % with any alarm, mean share %")
    print(
        pd.DataFrame({"judged": T.notna().sum(), "any": (T > 0).sum() / T.notna().sum() * 100, "share": T.mean() * 100})
        .round(0)
        .to_string()
    )
    for k in ("real", "5 pts"):
        for n in ("cold<200", "cold<250", "NOx g/s from ppm"):
            a, b = T[(k, "EPA columns")], T[(k, n)]
            ok = a.notna() & b.notna()
            print(k, n, "same alarm/no alarm on %.0f%%" % (((a > 0) == (b > 0))[ok].mean() * 100), "of", ok.sum())
    print("seconds per analysis", np.median([r[1] for r in R]).round(2), "max", max(r[1] for r in R))
    print("rebuilt/real NOx mass", np.quantile([r[3] for r in R], [0.05, 0.5, 0.95]).round(3))
