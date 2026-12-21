"""Can cold-catalyst driving stand in for a NOx sensor before the catalyst? 2018 + 2016 development trucks."""

import glob, os, numpy as np, pandas as pd

B = [0, 100, 150, 175, 200, 225, 250, 275, 300, 350, 400, 600]
out = {}
cnt = {}
for p in sorted(glob.glob("data/cache/201[68]/*.parquet")):
    d = pd.read_parquet(p, columns=["nox_gs", "co2_gs", "exhaust_c", "zero_check", "regen", "power_kw"])
    k = os.path.basename(p).split("__")[0]
    d = d[(d.zero_check != 1) & (d.regen != 1) & (d.co2_gs > 1)].dropna(subset=["nox_gs", "co2_gs", "exhaust_c"])
    g = d.groupby(pd.cut(d.exhaust_c, B), observed=False)[["nox_gs", "co2_gs"]].sum()
    n = d.groupby(pd.cut(d.exhaust_c, B), observed=False).size()
    out.setdefault(k, []).append(g)
    cnt.setdefault(k, []).append(n)
R = pd.DataFrame(
    {k: (lambda s, n: (s.nox_gs / s.co2_gs * 1000).where(n >= 120))(sum(v), sum(cnt[k])) for k, v in out.items()}
).T
R.columns = [str(i.left) for i in R.columns]
print("g NOx per kg CO2 by exhaust temperature (left edge, C); quantiles over trucks")
print(R.quantile([0.1, 0.25, 0.5, 0.75, 0.9]).round(2).to_string())
print("trucks with data", R.notna().sum().to_dict())
fam = R.groupby(lambda k: k.split("_")[0]).median().round(2)
print(fam.to_string())
cold = R[["100", "150"]].max(axis=1)
hot = R[["250", "275", "300", "350"]].median(axis=1)
e = (1 - hot / cold) * 100
print(
    "implied efficiency % quantiles",
    e.quantile([0.05, 0.1, 0.25, 0.5, 0.75, 0.9]).round(0).to_dict(),
    "| trucks with a cold reference",
    int(e.notna().sum()),
    "of",
    len(R),
    "| below 50%:",
    e[e < 50].round(0).to_dict(),
)
