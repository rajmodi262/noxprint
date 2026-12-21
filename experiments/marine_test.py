"""Own-normal test on real faults of a marine diesel. Rules: docs/MARINE_TEST_RULE.md"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data/marine_faults/Marine_Engine_Fault_Data"
FAULTS = {"AF_Clogging": "Air filter blocked", "AC_Fouling": "Air cooler dirty",
          "Turbine_Degradation": "Turbine worn", "Pump_Cavitation": "Water pump fault"}
SENSORS = ["Max. In-Cylinder Press. No.1", "Max. In-Cylinder Press. No.2", "Max. In-Cylinder Press. No.3",
           "Charge Air Press.", "Fuel Flow", "No.1 Exh.Gas Temp.", "No.2 Exh.Gas Temp.", "No.3 Exh.Gas Temp.",
           "Exh.Gas Temp. Turbine In", "Exh.Gas Temp. Turbine Out", "Cooling Water Temp. Engine In",
           "Cooling Water Temp. Engine Out I", "Cooling Water Temp. Engine Out II", "Cooling Water Temp. Engine Out III",
           "LO Temp. Engine In", "LO Temp. Engine Out", "LO Cooling Water Temp. Out", "Charge Air IC Air Temp. In",
           "Charge Air IC Air Temp. Out", "Charge Air IC Cooling Water Temp. Out", "LO Temp. TCH In", "LO Temp. TCH Out",
           "LO Circulating Pump Press.", "Fuel transfer pump Press.", "Fresh Cooling Water Press.", "Sea Cooling Water Press.",
           "TCH LO pump Press.", "Fuel Injector Cooling Oil Press.", "Engine Cooling water flow", "LO Cooling water flow",
           "Charge Air IC Cooling water flow", "TCH LO Cooling water flow"]
BLOCK = 300  # seconds


def read(path):
    d = pd.read_csv(path, skiprows=[1, 2], low_memory=False)
    d[SENSORS] = d[SENSORS].apply(pd.to_numeric, errors="coerce").where(lambda x: x < 900)  # 999 = sensor not connected
    return d


def blocks(d, start):
    """5-minute averages; a last part shorter than 4 minutes is dropped."""
    n = ((d.Time_rel - start) // BLOCK).astype(int)
    out = d.groupby(n)[SENSORS].mean()
    return out[d.groupby(n).size() >= 120]


def load():
    runs = []
    for folder, fault in FAULTS.items():
        for path in sorted((DATA / folder).glob("*.csv")):
            d = read(path)
            ok, bad = d[d["Anomaly State"] == 0], d[d["Anomaly State"] == 1]
            t0, t1 = ok.Time_rel.iloc[0], ok.Time_rel.iloc[-1]
            mid = (t0 + t1) / 2
            normal = ok[ok.Time_rel < mid][SENSORS].mean()
            runs.append(dict(fault=fault, load=int(path.stem.split("_")[-2]), speed=ok["Engine Speed"].median(),
                             held=blocks(ok[ok.Time_rel >= mid], mid) - normal,
                             after=blocks(bad, bad.Time_rel.iloc[0]) - normal, normal=normal))
    return runs


def scale(runs):
    """How much each sensor drifts while the engine is normal."""
    held = pd.concat([r["held"] for r in runs])
    spread = np.sqrt((held ** 2).mean())
    return spread.where(spread > 1e-9)


def pairs(change, size):
    """Third largest change, kept only when two averages in a row have it."""
    s = np.sort((change / size).abs().fillna(0).to_numpy(), axis=1)[:, -3]
    return np.minimum(s[1:], s[:-1])


def direction(run, size):
    """Which sensors moved, over the last third of the fault."""
    a = run["after"]
    v = (a.iloc[-(len(a) // 3):].mean() / size).fillna(0).to_numpy()
    return v / np.linalg.norm(v)


def outside_fixed(run, ref):
    """Ordinary fixed limits: outside the healthy range of the reference file at the same speed."""
    near = ref[(ref["Engine Speed"] - run["speed"]).abs() < 10][SENSORS]
    lo, hi = near.min(), near.max()

    def alarm(part):
        x = part + run["normal"]
        out = np.sort(((x < lo) | (x > hi)).to_numpy(), axis=1)[:, -3]
        return bool((out[1:] & out[:-1]).any())
    return alarm(run["held"]), alarm(run["after"])


def main():
    runs, ref = load(), read(DATA / "Reference_Data.csv")
    rows, moved = [], []
    for i, r in enumerate(runs):
        others = runs[:i] + runs[i + 1:]
        size = scale(others)
        limit = max(pairs(o["held"], size).max() for o in others)
        held, after = pairs(r["held"], size), pairs(r["after"], size)
        hit = np.flatnonzero(after > limit)
        guide = {f: np.mean([direction(o, size) for o in others if o["fault"] == f], axis=0) for f in FAULTS.values()}
        mine = direction(r, size)
        named = max(guide, key=lambda f: mine @ guide[f] / np.linalg.norm(guide[f]))
        fixed_held, fixed_after = outside_fixed(r, ref)
        rows.append(dict(fault=r["fault"], load=r["load"], limit=limit, normal_score=held.max(), fault_score=after.max(),
                         false_alarm=bool(held.max() > limit), alarm=bool(len(hit)),
                         minutes_to_alarm=(hit[0] + 2) * BLOCK / 60 if len(hit) else np.nan,
                         alarm_same_time=bool((after[:len(held)] > limit).any()), named=named,
                         fixed_false_alarm=fixed_held, fixed_alarm=fixed_after))
        z = (r["after"].iloc[-(len(r["after"]) // 3):].mean() / size)
        moved += [dict(fault=r["fault"], load=r["load"], sensor=s, change=z[s]) for s in z.abs().nlargest(5).index]
    t = pd.DataFrame(rows)
    t.to_csv(ROOT / "experiments/marine_result.csv", index=False)
    pd.DataFrame(moved).to_csv(ROOT / "experiments/marine_sensors.csv", index=False)
    b = [t.alarm.sum(), t.false_alarm.sum(), (t.named == t.fault).sum()]
    text = "\n".join([t.round(1).to_string(index=False), "",
        f"B1 faults found       {b[0]}/13  {'PASS' if b[0] >= 10 else 'FAIL'}",
        f"B2 normal parts alarm {b[1]}/13  {'PASS' if b[1] <= 2 else 'FAIL'}",
        f"B3 fault named right  {b[2]}/13  {'PASS' if b[2] >= 8 else 'FAIL'}",
        f"Found when watched only as long as the normal part: {t.alarm_same_time.sum()}/13",
        f"Middle time to alarm: {t.minutes_to_alarm.median():.0f} minutes",
        f"Fixed limits: {t.fixed_alarm.sum()}/13 found, {t.fixed_false_alarm.sum()}/13 normal parts alarm"])
    (ROOT / "experiments/marine_result.txt").write_text(text, encoding="utf8")
    print(text)


if __name__ == "__main__":
    main()
