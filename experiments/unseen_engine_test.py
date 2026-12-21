"""An engine and faults that this project had not seen. Rules: docs/UNSEEN_ENGINE_RULE.md

python experiments/unseen_engine_test.py          the 4 normal runs only
python experiments/unseen_engine_test.py sealed   the 40 fault runs, opened once
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data/l6160"
LOADS = {25: "25%Load_500rpm", 50: "50%Load_650rpm", 75: "75%Load_850rpm", 100: "100%Load_1000rpm"}
SIGNS = ["boost", "cooler loss", "compressor heat", "exhaust heat", "turbine back pressure", "peak pressure", "peak temperature", "power", "fuel per kWh"]
# expected direction of each sign, from engine theory. 0 = little or no change, 2 = the main sign of this fault
FAULTS = {
    "d1": ("Compressor fouled", "Air path", [-1, 0, 2, 1, 0, -1, 1, -.5, 1]),
    "d2": ("Air cooler blocked", "Air path", [-1, 2, 0, 1, 0, -1, 1, -.5, 1]),
    "d3": ("Injection too early", "Fuel", [-.5, 0, 0, -1, 0, 2, 1, .5, -.5]),
    "d4": ("Injector nozzle blocked", "Fuel", [-1, 0, 0, -1, 0, -1, -1, -2, .5]),
    "d5": ("One weak cylinder", "Fuel", [-.5, 0, 0, -.5, 0, 0, 0, -1, .5]),
    "d6": ("Combustion too late", "Fuel", [.5, 0, 0, 2, 0, -2, -1, -1, 1]),
    "d7": ("Exhaust valve closes early", "Wear", [.5, 0, 0, .5, 0, .5, 0, -1, 1]),
    "d8": ("Cylinder leaks", "Wear", [0, 0, 0, .5, 0, -1, -1, -1, 1]),
    "d9": ("Turbine fouled", "Air path", [-2, 0, 0, 1, 1, -1, 1, -.5, 1]),
    "d10": ("Low compression", "Wear", [0, 0, 0, .5, 0, -2, -.5, -.5, .5])}


def read(load, state):
    gas = pd.read_csv(DATA / f"Bench_Thermal_{LOADS[load]}_{state}.csv").filter(regex=r"^p\d")
    work = pd.read_csv(DATA / f"Bench_Performance_{LOADS[load]}_{state}.csv").iloc[0]
    return gas, work


def signs(gas, work):
    g = gas.mean()
    heat = (g.p2 - 298) / ((g.p1 / 101325) ** .286 - 1)          # temperature rise for the same pressure rise; the room is at 25 C
    return np.log([g.p18, g.p1 / g.p4, heat, (g.p12 * g.p14 * g.p19 * g.p22) ** .25, g.p15, work.p7, work.p8, work.p9, work.p10])


def limits():
    """From the normal runs: how much each sign moves when the 15 rows are drawn again."""
    rng, sd = np.random.default_rng(0), []
    for load in LOADS:
        gas, work = read(load, "d11")
        sd.append(np.std([signs(gas.iloc[rng.integers(0, len(gas), len(gas))], work) for _ in range(300)], axis=0))
    return np.maximum(4 * np.max(sd, axis=0) * np.sqrt(2), .01)


def name(move, limit):
    x = move / limit
    x = np.sign(x) * np.log1p(np.abs(x))                        # a very large move must not hide the others
    fit = {k: x @ np.array(d) / np.linalg.norm(x) / np.linalg.norm(d) for k, (_, _, d) in FAULTS.items()}
    return max(fit, key=fit.get)


def main(sealed):
    limit = limits()
    lines = ["Limits: " + ", ".join(f"{n} {v:.1%}" for n, v in zip(SIGNS, limit))]
    normal = 0
    for load in LOADS:
        gas, work = read(load, "d11")
        normal += bool((np.abs(signs(gas[::2], work) - signs(gas[1::2], work)) > limit).any())
    if sealed:
        rows = []
        for load in LOADS:
            base = signs(*read(load, "d11"))
            for k, (words, system, _) in FAULTS.items():
                move = signs(*read(load, k)) - base
                alarm = bool((np.abs(move) > limit).any())
                got = name(move, limit)
                rows.append(dict(fault=words, system=system, load=load, alarm=alarm, named=FAULTS[got][0] if alarm else "no alarm",
                                 named_system=FAULTS[got][1] if alarm else "no alarm", **{n: 100 * (np.exp(m) - 1) for n, m in zip(SIGNS, move)}))
        t = pd.DataFrame(rows)
        t.to_csv(ROOT / "experiments/unseen_engine_result.csv", index=False)
        found, system, right = t.alarm.sum(), (t.system == t.named_system).sum(), (t.fault == t.named).sum()
        mark = lambda ok: "PASS" if ok else "FAIL"
        lines += ["", t.round(1).to_string(index=False), "", f"U1 fault runs with an alarm  {found}/40  {mark(found >= 32)}"]
    lines.append(f"U2 normal runs with an alarm {normal}/4  {'PASS' if normal == 0 else 'FAIL'}")
    if sealed:
        lines += [f"U3 right system named        {system}/40  {mark(system >= 26)}", f"U4 right fault named         {right}/40  {mark(right >= 16)}"]
        (ROOT / "experiments/unseen_engine_result.txt").write_text("\n".join(lines), encoding="utf8")
    print("\n".join(lines))


if __name__ == "__main__":
    main("sealed" in sys.argv)
