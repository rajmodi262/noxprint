"""Quality and key numbers of every recording. Writes data_audit.csv and data_summary.txt. python experiments/data_audit.py"""

import glob, os, sys, warnings

warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, "src")
from noxprint import method as M, coldkey as K, features as X

CHANNELS = [
    "speed_kmh",
    "coolant_c",
    "intake_c",
    "boost_bar",
    "exhaust_c",
    "nox_ppm",
    "co2_pct",
    "nox_gs",
    "co2_gs",
    "power_kw",
]


def one(p):
    d = pd.read_parquet(p)
    ok = M.usable(d)
    w = X.window_table(d)
    r = w.ratio if len(w) else pd.Series(dtype=float)
    moving = d.speed_kmh > 2
    ref, own = K.reference(d)
    hot = ok & (d.exhaust_c >= 250).to_numpy()
    jump = d.time_s.diff().iloc[1:]
    row = dict(
        files=os.path.basename(os.path.dirname(p)),
        truck=os.path.basename(p).split("__")[0],
        test=os.path.basename(p).split("__")[1][:-8],
        rows=len(d),
        hours=len(d) / 3600,
        time_gaps=int((jump > 1.5).sum()),
        longest_gap_s=float(jump.max()),
        repeated_seconds=int((jump < 0.5).sum()),
    )
    row |= {f"missing_{c}_pct": d[c].isna().mean() * 100 for c in CHANNELS}
    row |= dict(
        negative_nox=int((d.nox_ppm < 0).sum()),
        negative_co2=int((d.co2_gs < 0).sum()),
        cold_pct=(d.cold == 1).mean() * 100,
        regen_pct=(d.regen == 1).mean() * 100,
        zero_check_pct=(d.zero_check == 1).mean() * 100,
        usable_pct=ok.mean() * 100,
        idle_pct=(d.speed_kmh <= 2).mean() * 100,
        speed_mean=d.speed_kmh[moving].mean(),
        distance_km=d.speed_kmh.fillna(0).sum() / 3600,
        power_mean=d.power_kw.mean(),
        exhaust_mean=d.exhaust_c.mean(),
        exhaust_max=d.exhaust_c.max(),
        nox_mean=d.nox_ppm.mean(),
        nox_median=d.nox_ppm.median(),
        nox_p95=d.nox_ppm.quantile(0.95),
        nox_max=d.nox_ppm.max(),
        nox_total_g=d.nox_gs.sum(),
        co2_total_kg=d.co2_gs.sum() / 1000,
        windows=len(w),
        judged=len(w) >= 2 * M.MIN_WINDOWS + 5,
        ratio_median=r.median(),
        ratio_p90=r.quantile(0.9),
        ratio_spread=r.quantile(0.75) / max(r.quantile(0.25), 0.01) if len(r) else np.nan,
        halves_change=r.iloc[len(r) // 2 + 5 :].median() / max(r.iloc[: len(r) // 2].median(), 0.01)
        if len(r) > 12
        else np.nan,
        cold_reference=ref if own else np.nan,
        efficiency=K.efficiency(d),
        corr_nox_co2=d.nox_gs.corr(d.co2_gs),
        corr_nox_exhaust=d.nox_ppm.corr(d.exhaust_c),
        corr_nox_power=d.nox_gs.corr(d.power_kw),
        hot_hours=hot.sum() / 3600,
    )
    return row


if __name__ == "__main__":
    F = [p for y in (2016, 2018, "sealed") for p in sorted(glob.glob(f"data/cache/{y}/*.parquet"))]
    with ProcessPoolExecutor(5) as ex:
        T = pd.DataFrame(list(ex.map(one, F, chunksize=4)))
    T.round(3).to_csv("experiments/data_audit.csv", index=False)
    g = T.groupby("files")
    S = g.agg(
        trucks=("truck", "nunique"),
        trips=("test", "size"),
        hours=("hours", "sum"),
        rows=("rows", "sum"),
        usable_pct=("usable_pct", "mean"),
        judged=("judged", "sum"),
        idle_pct=("idle_pct", "mean"),
        nox_median_ppm=("nox_median", "median"),
        ratio_median=("ratio_median", "median"),
        efficiency=("efficiency", "median"),
    )
    miss = T[[c for c in T if c.startswith("missing")]].mean().rename(lambda c: c[8:-4])
    num = (
        T[
            [
                "speed_mean",
                "idle_pct",
                "power_mean",
                "exhaust_mean",
                "nox_mean",
                "ratio_median",
                "efficiency",
                "cold_pct",
                "hot_hours",
            ]
        ]
        .corr("spearman")["ratio_median"]
        .drop("ratio_median")
    )
    text = f"{len(T)} trips, {T.truck.nunique()} trucks, {T.hours.sum():.0f} hours, {T.rows.sum():,} rows\n\nBy file set\n{S.round(1).to_string()}\n\nMissing values, mean % per trip\n{miss.round(2).to_string()}\n\nTrips with time gaps: {(T.time_gaps > 0).sum()}, with repeated seconds: {(T.repeated_seconds > 0).sum()}, negative NOx rows: {T.negative_nox.sum():,}\n\nRank correlation of a trip's median NOx per CO2 with\n{num.round(2).to_string()}\n"
    open("experiments/data_summary.txt", "w").write(text)
    print(text)
