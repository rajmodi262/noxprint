"""Written AFTER the ship result: can load, copied readings or typing errors explain the cylinder change? No pass rule."""

import numpy as np
import pandas as pd
from ship_test import CYL, ROOT, against_others, main_engine

raw, d = main_engine()
gap = against_others(d)
out = ["Middle gap to the other five cylinders (C), by engine speed"]
band = pd.cut(d.Engine_RPM, [400, 650, 730, 780, 1000])
t = gap.groupby([band, d.year], observed=True).median().round(0)
t["hours"] = d.groupby([band, d.year], observed=True).size()
out += [t.to_string(), "", "Average of the six cylinders and the Navy's own limit of 390 C"]
out += [
    pd.DataFrame(
        dict(
            average=d.groupby("year")[CYL].mean().mean(axis=1).round(0),
            hottest=d[CYL].max(axis=1).groupby(d.year).median(),
            rounds_over_390=(d[CYL] > 390).any(axis=1).groupby(d.year).mean().mul(100).round(1),
        )
    ).to_string(),
    "",
]
same = d[CYL].diff().abs().sum(axis=1) == 0
out += [
    "Rounds where all six cylinder numbers repeat the round before: "
    + str(same.groupby(d.year).mean().mul(100).round(0).to_dict())
    + " %"
]
fresh = gap[~same]
out += ["Without repeated rounds, middle gap by year", fresh.groupby(d.year[~same]).median().round(0).to_string(), ""]
mean100 = gap.groupby([d.year, d.groupby("year").cumcount() // 100]).mean()
inside = mean100.groupby(level=0).std().round(1)
out += ["How much a 100-hour average moves inside one year (C)", inside.to_string(), ""]
out += [
    f"Hour meter: {pd.to_numeric(raw['Propulsion Hour Meter'], errors='coerce').groupby(raw.year).median().to_dict()}",
    "",
]
for side in ("port", "starboard"):
    g = pd.concat(
        [
            x.assign(year=int(y))
            for y, x in pd.read_excel(ROOT / f"data/ship/{side}_generator_2021_2025.xlsx", sheet_name=None).items()
        ]
    )
    for c in ("RPM", "kW", "Oil_Pressure", "Fuel_Pressure", "Exhaust_Temp", "Battery_Voltage", "Oil_Temp"):
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g = g[g.RPM > 1000]
    swapped = (g.Fuel_Pressure > 150) & (g.Exhaust_Temp < 150)
    out += [
        f"{side}: {len(g)} running rounds, {int(swapped.sum())} with numbers in the wrong columns, {int((g.Battery_Voltage > 30).sum())} impossible battery voltages"
    ]
    ok = g[g.kW.between(90, 130) & ~swapped]
    out += [
        ok.groupby("year")[["Oil_Pressure", "Exhaust_Temp", "Oil_Temp"]]
        .median()
        .assign(rounds=ok.groupby("year").size())
        .to_string(),
        "",
    ]
text = "\n".join(out)
(ROOT / "experiments/ship_followup.txt").write_text(text, encoding="utf8")
print(text)
