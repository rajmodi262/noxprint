"""Do heat, height and hills raise alarms or move the NOx level? And how still can the readings of a real recording be?
Nothing was added to these trips. They had been opened before, so this is not a new test. Writes weather.txt"""

import glob
import os
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path[:0] = ["src", "experiments"]
from noxprint import analyse


def one(path):
    d = pd.read_parquet(path)
    r = analyse.analyse(d, analyse.load_model())
    on = d.co2_gs > 0.5
    spread = lambda c: float(d[c].max() - d[c].min())
    still = lambda c: float((d[c][on].diff() == 0).mean())
    judged = r["status"] != "short"
    return dict(
        test=os.path.basename(path)[:-8].split("__")[-1], family=os.path.basename(path).split("_")[0], judged=judged,
        alarm=r["status"] == "pattern", peer=r["peer"], why=r.get("why_short", ""),
        rise=float(np.median(r["now_ratio"]) / max(r["normal_median"], 1e-6)) if judged else np.nan,
        nox_range=spread("nox_ppm"), exhaust_range=spread("exhaust_c"), co2_range=spread("co2_gs"),
        exhaust_still=still("exhaust_c"), co2_still=still("co2_gs"),
    )  # fmt: skip


if __name__ == "__main__":
    files = [f for k in ("2016", "2018", "sealed", "recall") for f in sorted(glob.glob(f"data/cache/{k}/*.parquet"))]
    with ProcessPoolExecutor(8) as pool:
        R = pd.DataFrame(pool.map(one, files, chunksize=4)).drop_duplicates("test")
    W = pd.read_csv("experiments/weather.csv").drop(columns="file").drop_duplicates("test")
    D = R.merge(W, on="test")
    J = D[D.judged].copy()
    J["level"] = np.log(J.peer + 0.05) - J.groupby("family").peer.transform(lambda v: np.log(v + 0.05).median())
    say = [
        f"{len(R)} recordings, {len(D)} with weather, {len(J)} judged, {int(J.alarm.sum())} of them with an alarm and nothing added.",
        "",
    ]
    for c, cuts, words in (("outside_c", (10, 25), "Outside temperature, C"), ("height_m", (100, 500), "Height, m"),
                           ("climb_m", (100, 400), "Lowest to highest point, m"), ("water_g_per_kg", (5, 12), "Water in the air, g/kg")):  # fmt: skip
        g = J.groupby(pd.cut(J[c], [-np.inf, *cuts, np.inf]), observed=True).alarm.agg(["size", "sum"])
        say.append(
            words
            + ": "
            + "; ".join(f"{k}: {int(s)} alarms in {int(n)} trips ({100 * s / n:.0f}%)" for k, (n, s) in g.iterrows())
        )
        x = J[[c, "level"]].dropna()
        rho, p = spearmanr(x[c], x.level)
        say.append(f"  NOx level against the same family: rank correlation {rho:+.2f} (p = {p:.2f}, {len(x)} trips)")
    month = pd.to_datetime(J.date, format="%Y%m%d", errors="coerce").dt.month
    for name, at in (
        ("June to August", month.isin([6, 7, 8])),
        ("December to February", month.isin([12, 1, 2])),
        ("other months", month.notna() & ~month.isin([6, 7, 8, 12, 1, 2])),
    ):
        say.append(f"{name}: {int(J.alarm[at].sum())} alarms in {int(at.sum())} trips")
    say += [
        "",
        "How still a real recording can be, lowest five values",
    ]
    for c in ("nox_range", "exhaust_range", "co2_range"):
        say.append(f"  {c}: {', '.join(f'{v:.1f}' for v in R[c].nsmallest(5))}")
    for c in ("exhaust_still", "co2_still"):
        say.append(
            f"  {c}, highest share of repeated readings with the engine running: {', '.join(f'{v:.2f}' for v in R[c].nlargest(5))}"
        )
    say.append(
        f"\nMiddle value fell to under 2/3 of usual in {100 * (J.rise < 2 / 3).mean():.0f}%, under 1/2 in {100 * (J.rise < 0.5).mean():.0f}%, under 1/3 in {100 * (J.rise < 1 / 3).mean():.0f}% of trips with nothing added."
    )
    open("experiments/weather.txt", "w", encoding="utf-8").write("\n".join(say) + "\n")
    print("\n".join(say))
