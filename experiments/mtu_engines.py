"""What is a normal NOx level for an mtu engine? Official EPA type-test results, turned into NOxPrint's unit (g NOx per kg CO2).

Type-test averages at set loads, not recordings. No fault can be seen here.
"""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parents[1]
TRUCK_LIMIT = 0.5942  # g/kg, from 146 truck engines


def nonroad():
    x = pd.read_excel(ROOT / "data/epa_cert/nonroad_2011_present.xlsx", sheet_name=0, header=None, skiprows=2)
    t = pd.DataFrame(
        {
            "year": x[0],
            "family": x[1],
            "maker": x[2].astype(str),
            "power": x[7],
            "tier": x[9],
            "catalyst": x[16].astype(str),
            "nox": x[18],
            "co2": x[22],
            "model": x[39].astype(str),
            "litres": x[41],
            "fuel": x[42],
            "test": x[44],
        }
    )
    return tidy(t)


def marine():
    x = pd.read_excel(ROOT / "data/epa_cert/marine_2000_present.xlsx", sheet_name="Test Info", header=None, skiprows=2)
    t = pd.DataFrame(
        {
            "year": x[0],
            "maker": x[1].astype(str),
            "family": x[2],
            "model": x[6].astype(str),
            "kw": x[8],
            "test": x[12],
            "nox": x[18],
            "co2": x[22],
            "catalyst": x[36].astype(str),
        }
    )
    return tidy(t)


def tidy(t):
    for c in ("nox", "co2"):
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t["co2"] = t.co2.where(t.co2 > 5, t.co2 * 1000)  # a few are typed in kg
    t = t[t.co2.between(500, 1000) & t.nox.gt(0)].copy()  # a diesel gives about 600 to 800 g of CO2 per kWh
    t["ratio"] = t.nox / t.co2 * 1000
    t["mtu"] = t.maker.str.contains("rolls-royce solutions|mtu|tognum", case=False)
    return t


def main():
    t = nonroad()
    t["scr"] = t.catalyst.str.contains("selective", case=False)
    big = t[t.power.astype(str).str.contains("560|900|2237") & ~t.power.astype(str).str.contains("<=560")]
    m = t[t.mtu]
    table = (
        m.groupby(["model", "tier", "scr"])
        .agg(
            first=("year", "min"),
            last=("year", "max"),
            tests=("ratio", "size"),
            nox=("nox", "median"),
            co2=("co2", "median"),
            ratio=("ratio", "median"),
        )
        .reset_index()
        .sort_values("ratio")
    )
    table.to_csv(ROOT / "experiments/mtu_engines.csv", index=False)
    same = m[m.model == "20V4000G94S"].groupby("scr").ratio.median()
    out, after = same[False], same[True]
    lines = [
        f"{len(m)} nonroad test results of mtu engines, {m.model.nunique()} models, model years {m.year.min()} to {m.year.max()}",
        "",
        table.round(2).to_string(index=False),
        "",
        "The same engine model, 20V4000G94S, certified with and without an NOx catalyst (two engine families):",
        f"  without {out:.2f} g/kg, with {after:.2f} g/kg: {1 - after / out:.0%} of the NOx is removed on the test cycle",
        f"  the truck limit of {TRUCK_LIMIT} g/kg would call this healthy engine too high: {after > TRUCK_LIMIT}",
        f"  if the catalyst lost 5 points, the level would go from {after:.2f} to {after + 0.05 * out:.2f} g/kg ({0.05 * out / after:+.0%})  (calculated)",
        f"  if it lost 10 points: {after + 0.1 * out:.2f} g/kg ({0.1 * out / after:+.0%})  (calculated)",
        "",
        f"All makers above 560 kW: {big.scr.sum()} results with an NOx catalyst, middle {big[big.scr].ratio.median():.2f} g/kg, "
        f"middle 80% {big[big.scr].ratio.quantile(0.1):.2f} to {big[big.scr].ratio.quantile(0.9):.2f}; {100 * (big[big.scr].ratio > TRUCK_LIMIT).mean():.0f}% are above the truck limit",
    ]
    s = marine()
    s = s[s.mtu]
    lines += [
        "",
        f"Ship engines: {len(s)} test results of mtu engines with CO2, model years {s.year.min()} to {s.year.max()}",
    ]
    if len(s):
        lines.append(
            s.groupby(["model", "catalyst"])
            .agg(tests=("ratio", "size"), nox=("nox", "median"), ratio=("ratio", "median"))
            .round(2)
            .to_string()
        )
    text = "\n".join(lines)
    (ROOT / "experiments/mtu_engines.txt").write_text(text, encoding="utf8")
    print(text)


if __name__ == "__main__":
    main()
