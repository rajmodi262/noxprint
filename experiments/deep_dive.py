"""Facts about the recordings that the main analysis did not need but a strict analyst would ask for. Writes deep_dive.txt"""

import glob
import os
import sys
import time

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, "src")
from noxprint import method as M, coldkey as K

out = []


def say(name, value):
    if isinstance(value, (pd.Series, dict)):
        value = "  ".join(
            f"{k}: {v:.3g}" if isinstance(v, (float, np.floating)) else f"{k}: {v}" for k, v in dict(value).items()
        )
    elif isinstance(value, (float, np.floating)):
        value = f"{value:.4g}"
    out.append(f"{name} = {value}")
    print(out[-1], flush=True)


def runs(flag):
    d = np.diff(np.r_[0, np.asarray(flag, int), 0])
    return np.flatnonzero(d == -1) - np.flatnonzero(d == 1)


files = [p for p in sorted(glob.glob("data/cache/*/*.parquet"))]
t0 = time.perf_counter()
D = [pd.read_parquet(p) for p in files]
say("seconds to read all 165 trips", time.perf_counter() - t0)
say("megabytes on disk", sum(map(os.path.getsize, files)) / 1e6)
say("megabytes in memory", sum(d.memory_usage().sum() for d in D) / 1e6)
name = [os.path.basename(p)[:-8].split("__")[0] for p in files]
fam = [n.split("_")[0].replace("2016-", "") for n in name]
A = pd.concat([d.assign(trip=i) for i, d in enumerate(D)], ignore_index=True)
A["trip"] = A.trip.astype("int16")
ok = A.nox_gs.notna() & A.co2_gs.notna() & (A.zero_check != 1)
G = A[ok]


def share(mask, col):
    return 100 * G[col][mask.reindex(G.index)].sum() / G[col].sum()


def table(key, bins, labels=None):
    g = G.groupby(pd.cut(G[key], bins, labels=labels), observed=True)
    return (g.nox_gs.sum() / g.co2_gs.sum() * 1000).round(3)


# speed and driving
say(
    "time by speed band %",
    (
        pd.cut(
            A.speed_kmh, [-1, 1, 30, 60, 90, 300], labels=["standing", "to 30", "30-60", "60-90", "over 90"]
        ).value_counts(normalize=True, sort=False)
        * 100
    ).round(1),
)
say("highest speed km/h", A.speed_kmh.max())
stops = [runs(d.speed_kmh.fillna(99) < 1) for d in D]
S = np.concatenate(stops)
say("stops total", len(S))
say("median stop s", np.median(S))
say("longest stop min", S.max() / 60)
km = np.array([d.speed_kmh.sum() / 3600 for d in D])
say("median stops per 100 km", np.median([len(s) / max(k, 1) * 100 for s, k in zip(stops, km)]))
say("total km", km.sum())
acc = A.speed_kmh.diff(5).where(A.trip.diff(5) == 0) / 5
G = G.assign(acc=acc)
say(
    "NOx per CO2 braking / steady / speeding up",
    table("acc", [-20, -0.5, 0.5, 20], ["braking", "steady", "speeding up"]),
)
for k, b in (
    ("speed_kmh", [-1, 1, 30, 60, 90, 300]),
    ("power_kw", [-1, 20, 60, 120, 200, 600]),
    ("exhaust_c", [0, 100, 150, 200, 250, 300, 350, 400, 600]),
    ("coolant_c", [0, 40, 60, 80, 90, 130]),
    ("intake_c", [0, 30, 40, 50, 60, 120]),
    ("boost_bar", [-1, 1.1, 1.5, 2, 3, 6]),
):
    say(f"NOx g per kg CO2 by {k}", table(k, b).rename(str))
for n, m in (
    ("cold", G.cold == 1),
    ("filter cleaning", G.regen == 1),
    ("standing", G.speed_kmh < 1),
    ("NTE zone", G.nte_zone == 1),
):
    say(f"{n}: share % of time, CO2, NOx", f"{100 * m.mean():.1f}, {share(m, 'co2_gs'):.1f}, {share(m, 'nox_gs'):.1f}")
v = np.sort(G.nox_gs.clip(lower=0).to_numpy())[::-1]
c = np.cumsum(v) / v.sum()
say(
    "share % of NOx mass from the top 1, 5, 10% of seconds",
    ", ".join(f"{100 * c[int(len(v) * q)]:.0f}" for q in (0.01, 0.05, 0.1)),
)
# signal behaviour
say("readings that are whole ppm %", 100 * (A.nox_ppm.dropna() % 1 == 0).mean())
say("readings under 1 ppm %", 100 * (A.nox_ppm.dropna() < 1).mean())
say("readings under 5 ppm %", 100 * (A.nox_ppm.dropna() < 5).mean())
say("seconds above 2000, 5000 ppm", f"{(A.nox_ppm > 2000).sum()}, {(A.nox_ppm > 5000).sum()}")
hi = A[A.nox_ppm > 5000]
say("trips with over 5000 ppm", {name[i]: int(n) for i, n in hi.trip.value_counts().items()})


def lagcorr(a, b, lags):
    return pd.Series({lag: np.nanmedian([d[a].corr(d[b].shift(lag)) for d in D[::3]]) for lag in lags})


say("NOx with its own past, lag s", lagcorr("nox_ppm", "nox_ppm", (1, 5, 10, 30, 60, 300, 600)).round(2))
say("CO2 flow with its own past", lagcorr("co2_gs", "co2_gs", (1, 10, 60, 300)).round(2))
x = lagcorr("nox_ppm", "power_kw", range(0, 31, 2))
say("best delay power to NOx s", int(x.idxmax()))
x = lagcorr("exhaust_c", "power_kw", (0, 10, 20, 30, 45, 60, 90, 120, 180, 240, 300))
say("exhaust after power, correlation by delay s", x.round(2))
say(
    "longest run of one same NOx value s, median trip, max",
    f"{np.median([max(runs(d.nox_ppm.diff() == 0), default=0) for d in D]):.0f}, {max(max(runs(d.nox_ppm.diff() == 0), default=0) for d in D)}",
)
gap = np.concatenate([runs(d.nox_ppm.isna()) for d in D])
say("blocks of missing NOx: count, median s, longest min", f"{len(gap)}, {np.median(gap):.0f}, {gap.max() / 60:.0f}")
say("missing NOx during zero check %", 100 * (A.zero_check[A.nox_ppm.isna()] == 1).mean())
say("missing power where speed is missing too %", 100 * A.speed_kmh.isna()[A.power_kw.isna()].mean())
z = [len(runs(d.zero_check == 1)) for d in D]
say("zero checks per trip, median", np.median(z))
say("zero check length s, median", np.median(np.concatenate([runs(d.zero_check == 1) for d in D])))
say("trips with filter cleaning", sum((d.regen == 1).any() for d in D))
r = np.concatenate([runs(d.regen == 1) for d in D])
say("filter cleaning length min, median of runs over 1 min", np.median(r[r > 60]) / 60)
# warm-up and cooling
w = [np.flatnonzero(d.exhaust_c.to_numpy() >= 200) for d in D if d.exhaust_c.head(60).median() < 60]
say("cold starts: trips, median min to 200 C", f"{len(w)}, {np.median([i[0] for i in w if len(i)]) / 60:.0f}")
say("trips that start cold %", 100 * len(w) / len(D))
say("trips never at 250 C", sum((d.exhaust_c >= 250).sum() < 60 for d in D))
cool = []
for d in D:
    s = (d.speed_kmh.fillna(99) < 1).to_numpy()
    e = np.flatnonzero(np.diff(np.r_[0, s.astype(int), 0]) == 1)
    n = runs(s)
    T = d.exhaust_c.to_numpy()
    cool += [T[a] - T[a + 600] for a, length in zip(e, n) if length > 600]
say("exhaust fall in 10 min standing, median C", np.nanmedian(cool))
say("number of those stops", len(cool))
# amounts per trip
P = pd.DataFrame(
    {
        "fam": fam,
        "nox": [d.nox_gs.sum() for d in D],
        "co2": [d.co2_gs.sum() / 1000 for d in D],
        "km": km,
        "kwh": [d.power_kw.sum() / 3600 for d in D],
        "h": [len(d) / 3600 for d in D],
        "start": [d.time_s.iloc[0] / 3600 for d in D],
        "end": [d.time_s.iloc[-1] / 3600 for d in D],
        "full": [d.power_kw.notna().mean() > 0.9 and d.speed_kmh.notna().mean() > 0.9 for d in D],
    }
)
F = P[P.full]
say("trips with complete speed and power", len(F))
say("median g NOx per km", (F.nox / F.km).median())
say("median kg CO2 per km", (F.co2 / F.km).median())
say("median diesel L per 100 km (2.64 kg CO2 per L)", (F.co2 / 2.64 / F.km * 100).median())
say("median g NOx per kWh, quarters", (F.nox / F.kwh).quantile([0.25, 0.5, 0.75]).round(3))
say("trips under 0.27 g/kWh %", 100 * (F.nox / F.kwh < 0.27).mean())
say("rank correlation of g/kWh and g/kg CO2", (F.nox / F.kwh).corr(F.nox / F.co2, method="spearman"))
say("g CO2 per kWh median", (F.co2 / F.kwh).median() * 1000)
say("total NOx kg, CO2 t, MWh", f"{P.nox.sum() / 1000:.1f}, {P.co2.sum() / 1000:.1f}, {F.kwh.sum() / 1000:.1f}")
q = P.nox.sort_values(ascending=False).cumsum() / P.nox.sum()
say("trips that make half of all NOx", int((q < 0.5).sum() + 1))
say("start hour quarters", P.start.quantile([0.25, 0.5, 0.75]).round(1))
say("trips that pass midnight", int((P.end > 24).sum()))
say(
    "starts by part of day",
    pd.cut(P.start % 24, [0, 6, 9, 12, 18, 24], right=False).value_counts(sort=False).rename(str),
)
h = (G.time_s // 3600 % 24).astype(int)
g = G.groupby(h)
say("NOx per CO2 by hour of day", (g.nox_gs.sum() / g.co2_gs.sum() * 1000).round(2))
say(
    "trips per engine family: count, smallest, median, largest",
    f"{len(set(fam))}, {P.fam.value_counts().min()}, {P.fam.value_counts().median():.0f}, {P.fam.value_counts().max()}",
)
# windows
W = []
for i, d in enumerate(D):
    w = M.windows(d, M.usable(d))
    o = M.usable(d)
    if len(w):
        w["trip"] = i
        w["n"] = np.arange(len(w)) / len(w)
        w["load"] = w.co2_kg
        w["exhaust"] = [np.nanmean(d.exhaust_c.to_numpy()[a : a + 300]) for a in w.start_row]
        w["speed"] = [np.nanmean(d.speed_kmh.to_numpy()[a : a + 300]) for a in w.start_row]
        W.append(w)
W = pd.concat(W, ignore_index=True)
W["lv"] = M.log_ratio(W.ratio)
W["fam"] = [fam[i] for i in W.trip]
say("windows", len(W))
say("windows with ratio 0 %", 100 * (W.ratio == 0).mean())
say("ratio skew before and after log", f"{W.ratio.skew():.1f}, {W.lv.skew():.2f}")
say("ratio quantiles", W.ratio.quantile([0.05, 0.25, 0.5, 0.75, 0.95, 0.99]).round(3))
m = W.groupby("trip").lv.agg(["mean", "var", "size"])
m = m[m["size"] >= 85]
b, win = m["mean"].var(), m["var"].mean()
say("share of log variance between trips %", 100 * b / (b + win))
J = W[W.trip.isin(m.index)]
fm = J.groupby(["fam", "trip"]).lv.mean().reset_index()
say(
    "share of the between-trip variance that lies between families %",
    100 * (1 - fm.groupby("fam").lv.transform(lambda s: s - s.mean()).var() / fm.lv.var()),
)
say(
    "window log ratio with its own past, lag windows",
    pd.Series(
        {lag: np.nanmedian([g.lv.autocorr(lag) for _, g in J.groupby("trip")]) for lag in (1, 3, 5, 10, 20, 30, 60)}
    ).round(2),
)
rho = [np.clip([g.lv.autocorr(lag) for lag in range(1, 40)], 0, 1) for _, g in J.groupby("trip")]
say(
    "independent windows per 100, median",
    np.median([100 / (1 + 2 * np.nansum(np.where(np.cumprod(r > 0.05), r, 0))) for r in rho]),
)


def within(c):
    return J.groupby("trip").apply(lambda g: g.lv.corr(g[c], method="spearman")).median()


say(
    "within a trip, rank correlation of NOx per CO2 with exhaust, load, speed",
    f"{within('exhaust'):.2f}, {within('load'):.2f}, {within('speed'):.2f}",
)
X = J[["exhaust", "load", "speed", "lv", "trip"]].dropna()
X = X - X.groupby("trip").transform("mean").assign(trip=0)
B = np.c_[X.exhaust, X.load, X.speed]
e = X.lv - B @ np.linalg.lstsq(B, X.lv, rcond=None)[0]
say("within-trip change explained by exhaust, load and speed together (R2)", 1 - e.var() / X.lv.var())
H = J.groupby("trip").apply(
    lambda g: pd.Series(
        {
            "a": g.lv[: len(g) // 2].median(),
            "b": g.lv[len(g) // 2 + 5 :].median(),
            "ea": g.exhaust[: len(g) // 2].median(),
            "eb": g.exhaust[len(g) // 2 + 5 :].median(),
            "la": g.load[: len(g) // 2].median(),
            "lb": g.load[len(g) // 2 + 5 :].median(),
            "sa": g.lv[: len(g) // 2].std(),
            "sb": g.lv[len(g) // 2 + 5 :].std(),
        }
    )
)
d_ = H.b - H.a
say("first and second half, correlation of levels", H.a.corr(H.b))
say("second half higher in % of trips", 100 * (d_ > 0).mean())
say("trips whose halves differ by more than 2 times %", 100 * (d_.abs() > np.log(2)).mean())
say(
    "half change with exhaust change, with load change (rank)",
    f"{d_.corr(H.eb - H.ea, method='spearman'):.2f}, {d_.corr(H.lb - H.la, method='spearman'):.2f}",
)
say("spread of halves, first and second", f"{H.sa.median():.2f}, {H.sb.median():.2f}")


say("Wilcoxon p for second half against first", stats.wilcoxon(d_).pvalue)
g1 = m["mean"]
say("trip means look log-normal? Shapiro p", stats.shapiro(g1).pvalue)
med, mad = (
    J.groupby("trip").lv.transform("median"),
    J.groupby("trip").lv.transform(lambda s: 1.4826 * (s - s.median()).abs().median()),
)
say("windows beyond 3 robust deviations %", 100 * ((J.lv - med).abs() > 3 * mad).mean())
say(
    "windows needed against trips judged %",
    pd.Series(
        {
            k: 100 * (W.groupby("trip").size().reindex(range(165), fill_value=0) >= k).mean()
            for k in (40, 60, 85, 120, 180)
        }
    ).round(0),
)
say(
    "minutes of recording per usable window, median",
    np.median([len(d) / 60 / max(len(M.windows(d, M.usable(d))), 1) for d in D]),
)


# settings
def med_ratio(**k):
    return pd.Series([M.windows(d, M.usable(d), **k).ratio.median() for d in D])


base = med_ratio()
say(
    "median ratio with 2, 10, 15 min windows against 5 min, rank correlation",
    ", ".join(f"{base.corr(med_ratio(width=w, need=int(w * 2 / 3)), method='spearman'):.3f}" for w in (120, 600, 900)),
)


def spread(width):
    return np.nanmedian(
        [
            M.log_ratio(M.windows(d, M.usable(d), width=width, need=int(width * 2 / 3)).ratio).std()
            for d in D
            if len(M.windows(d, M.usable(d))) > 85
        ]
    )


say("spread of log ratio by window length s", {w: float(spread(w)) for w in (60, 120, 300, 600, 900)})


def thin(k):
    r = []
    for d in D[::3]:
        e = d.copy()
        e.loc[np.arange(len(e)) % k != 0, "nox_gs"] = np.nan
        a, b = M.windows(d, M.usable(d)), M.windows(e, M.usable(e), need=200 // k)
        if len(a) > 85:
            j = a.merge(b, on="start_row")
            r.append(
                np.median(
                    abs(np.log((j.nox_g_x / j.co2_kg_x * 1 + 0.05) / (j.nox_g_y / j.co2_kg_y + 0.05).clip(lower=0.01)))
                )
            )
    return np.median(r)


say(
    "typical change of a window if only every 2nd, 5th, 10th second is kept (log)",
    ", ".join(f"{thin(k):.3f}" for k in (2, 5, 10)),
)
s = pd.Series([K.ratio_between(d, 100, 175) for d in D])
say(
    "cold reference from 100-150 C against 100-175 C, rank correlation",
    s.corr(pd.Series([K.ratio_between(d, 100, 150) for d in D]), method="spearman"),
)
e5 = pd.Series([K.efficiency(d) for d in D])
say("efficiency quantiles", e5.quantile([0.05, 0.25, 0.5, 0.75, 0.95]).round(1))
say("trips without an efficiency", int(e5.isna().sum()))
fe = e5.groupby(fam).median().dropna()
say("family efficiency lowest, highest", f"{fe.idxmin()} {fe.min():.0f}, {fe.idxmax()} {fe.max():.0f}")
# trucks with more than one trip
t = P.assign(name=name, lv=[J.lv[J.trip == i].median() for i in range(165)]).dropna(subset=["lv"])
two = t[t.duplicated("name", keep=False)]
say(
    "trucks with two judged trips and their difference (log)",
    {k: float(g.lv.max() - g.lv.min()) for k, g in two.groupby("name")},
)
# trip summary structure
N = pd.read_csv("experiments/data_audit.csv")[
    [
        "idle_pct",
        "speed_mean",
        "power_mean",
        "exhaust_mean",
        "nox_mean",
        "ratio_median",
        "ratio_spread",
        "cold_pct",
        "usable_pct",
        "hours",
    ]
].dropna()
Z = (N - N.mean()) / N.std()
u = np.linalg.svd(Z.to_numpy(), full_matrices=False)
say(
    "trip table: variance in the first 3 main directions %",
    ", ".join(f"{100 * x:.0f}" for x in (u[1] ** 2 / (u[1] ** 2).sum())[:3]),
)
say(
    "strongest links in the trip table",
    {
        f"{a}~{b}": float(x)
        for (a, b), x in N.corr(method="spearman")
        .where(np.triu(np.ones((10, 10)), 1).astype(bool))
        .stack()
        .sort_values(key=abs, ascending=False)
        .head(6)
        .items()
    },
)
open("experiments/deep_dive.txt", "w", encoding="utf8").write("\n".join(out))
