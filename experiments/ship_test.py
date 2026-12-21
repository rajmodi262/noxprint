"""Cylinder against its five neighbours on a real ship engine. Rules: docs/MARINE_TEST_RULE.md"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parents[1]
CYL = [f"Cylinder_{i}" for i in range(1, 7)]


def main_engine():
    book = pd.read_excel(ROOT / "data/ship/main_engine_2022_2025.xlsx", sheet_name=None)
    d = pd.concat([x.assign(year=int(y)) for y, x in book.items()], ignore_index=True)
    d["when"] = pd.to_datetime(d["Date"].astype(str) + " " + d["Time"].astype(str), dayfirst=True, errors="coerce")
    for c in CYL + ["Engine_RPM"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    good = d["Engine_RPM"].between(400, 1000) & d[CYL].apply(lambda s: s.between(100, 600)).all(axis=1)
    return d, d[good].sort_values(["year", "when"], kind="stable").reset_index(drop=True)


def against_others(d):
    """Each cylinder minus the average of the other five, same hour."""
    total = d[CYL].sum(axis=1)
    return d[CYL].apply(lambda s: s - (total - s) / 5)


def main():
    raw, d = main_engine()
    gap = against_others(d)
    y = gap[d.year == 2022].reset_index(drop=True)
    a, b = int(len(y) * .4), int(len(y) * .7)
    normal = y[:a].mean()
    avg = lambda x: x.groupby(np.arange(len(x)) // 12).mean() - normal
    limit = np.percentile(avg(y[a:b]).abs().max(axis=1), 99)
    test = avg(y[b:])
    same = (test.abs().max(axis=1) > limit).mean()
    # +25 on one cylinder lowers the other five gaps by 5 each
    found = np.mean([((test + np.where(np.arange(6) == k, 25, -5)).abs().max(axis=1) > limit).mean() for k in range(6)])
    later = d.assign(**(gap - normal)).assign(n=d.groupby("year").cumcount() // 100)
    trend = later.groupby(["year", "n"])[CYL].mean().round(1)
    trend.insert(0, "start", later.groupby(["year", "n"]).when.min())
    trend.to_csv(ROOT / "experiments/ship_trend.csv")
    yearly = later.groupby("year")[CYL].mean().round(1)
    text = "\n".join([f"{len(raw)} rounds written down, {len(d)} usable with the engine running",
        f"Limit {limit:.1f} C",
        f"S1 simulated +25 C found {found:.0%}  {'PASS' if found >= .8 else 'FAIL'}",
        f"S2 unchanged alarms      {same:.0%}  {'PASS' if same <= .1 else 'FAIL'}", "",
        "Cylinder against the other five, change from early 2022 (C), yearly average", yearly.to_string(), "", trend.to_string()])
    (ROOT / "experiments/ship_result.txt").write_text(text, encoding="utf8")
    print(text)


if __name__ == "__main__":
    main()
