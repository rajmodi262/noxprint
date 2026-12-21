"""Tables and measures for the chart pages: ship sensors, injector, new engine, fleet."""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
import injector_test as inj


def injector():
    """One row per minute: peak pressure of each cylinder against its usual gap to the other two."""
    ref = inj.blocks(inj.DATA / "Reference_Data.csv")
    files = [(f, p) for folder, f in inj.FAULTS.items() for p in sorted((inj.DATA / folder).glob("*.csv"))]
    normal = [inj.blocks(p, 0) for _, p in files]
    parts = [
        ("Normal", p.stem, n, [ref] + normal[:i] + normal[i + 1 :]) for i, ((_, p), n) in enumerate(zip(files, normal))
    ]
    parts += [("Other fault", p.stem, inj.blocks(p, 1), [ref] + normal) for _, p in files]
    parts += [
        ("One hole blocked" if "Nozzle1" in p.stem else "Two holes blocked", p.stem, inj.blocks(p), [ref] + normal)
        for p in sorted((inj.DATA / "Injector_Nozzle").glob("*.csv"))
    ]
    out = []
    for kind, run, b, base in parts:
        usual = {t: inj.usual(t, base) for t in (b.torque / 100).round().unique() * 100}
        for k, (_, r) in enumerate(b.iterrows()):
            u = usual[round(r.torque / 100) * 100]
            out.append(
                dict(kind=kind, run=run, minute=k + 1, torque=r.torque)
                | {f"cylinder_{c}": round(r[c] - u[c - 1], 2) for c in (1, 2, 3)}
            )
    return pd.DataFrame(out)


def heat(measure, a, b, c):
    """Cell and text colours for a heat map: red up, blue-green down, dark for little change."""
    cell = f'VAR v = {measure} RETURN SWITCH(TRUE(), ISBLANK(v), "#0B161E", v >= {c}, "#FF5A3C", v >= {b}, "#A8402C", v >= {a}, "#5C2E26", v > -{a}, "#16252F", v > -{b}, "#1B4A55", v > -{c}, "#277E8C", "#43D6E6")'
    return (cell, ""), (f'VAR v = {measure} RETURN IF(ABS(v) >= {c}, "#03070B", "#EAF2F6")', "")


ship, engine = heat("[Change from usual]", 4, 8, 15), heat("[Change of sign]", 3, 10, 20)
TOP = "VAR n = COUNTROWS(trucks) VAR pick = TOPN(ROUND(n * {p} / 100, 0), trucks, trucks[score], DESC, trucks[place], ASC) VAR hit = SUMX(pick, trucks[repair]) "
CHECK = TOP.format(p="SELECTEDVALUE(check[check_pct], 5)")
# ISFILTERED: in a bin that only one cylinder reaches, SELECTEDVALUE alone would show that cylinder
ONE = (
    'VAR c = IF(ISFILTERED(injector[cylinder]), SELECTEDVALUE(injector[cylinder], "Cylinder 3"), "Cylinder 3") RETURN '
)
MEASURES = {
    "sensor_hours": {
        "Temperature": ("AVERAGE(sensor_hours[temp_c])", "0"),
        "Change from usual": ("ROUND(AVERAGE(sensor_hours[change_c]), 0)", "+0;-0;0"),
        "Running hours": ("DISTINCTCOUNT(sensor_hours[hour])", "#,0"),
        "Average speed": ("AVERAGE(sensor_hours[speed_rpm])", "0"),
        "Highest hourly temperature": ("MAX(sensor_hours[temp_c])", "0"),
        "Heat colour": ship[0],
        "Heat text": ship[1],
    },
    "injector": {
        "Peak pressure change": ("AVERAGE(injector[change_pct])", "+0.0;-0.0;0.0"),
        "Torque": ("AVERAGE(injector[torque_nm])", "#,0"),
        "Minutes": ("COUNTROWS(injector)", "#,0"),
        "Chosen cylinder": (ONE + "CALCULATE([Peak pressure change], injector[cylinder] = c)", "+0.0;-0.0;0.0"),
        "Share of minutes": (
            ONE
            + "VAR n = CALCULATE(COUNTROWS(injector), injector[cylinder] = c) RETURN DIVIDE(n, CALCULATE(COUNTROWS(injector), injector[cylinder] = c, ALL(injector[bin_pct])))",
            "0%",
        ),
        "Cylinder 3, one hole": (
            'CALCULATE([Peak pressure change], injector[kind] = "One hole blocked", injector[cylinder] = "Cylinder 3")',
            "+0.0;-0.0;0.0",
        ),
        "Cylinder 3, two holes": (
            'CALCULATE([Peak pressure change], injector[kind] = "Two holes blocked", injector[cylinder] = "Cylinder 3")',
            "+0.0;-0.0;0.0",
        ),
    },
    "new_engine": {
        "Change of sign": ("ROUND(AVERAGE(new_engine[change_pct]), 0)", "+0;-0;0"),
        "Sign colour": engine[0],
        "Sign text": engine[1],
        "Faults found": ("AVERAGE(new_engine[found])", "0%"),
        "Right system named": ("AVERAGE(new_engine[right_system])", "0%"),
        "Runs": ("COUNTROWS(new_engine) / 9", "0"),
    },
    "trucks": {
        "Trucks": ("COUNTROWS(trucks)", "#,0"),
        "Repair rate": ("AVERAGE(trucks[repair])", "0.0%"),
        "Repairs found": (CHECK + "RETURN DIVIDE(hit, SUM(trucks[repair]))", "0%"),
        "Trucks to check": (CHECK + "RETURN COUNTROWS(pick)", "#,0"),
        "Empty checks for each repair": (CHECK + "RETURN DIVIDE(COUNTROWS(pick) - hit, hit)", "0"),
        "Better than chance": (CHECK + "RETURN DIVIDE(hit / COUNTROWS(pick), [Repair rate])", '0.0"x"'),
        "With the score": (
            TOP.format(p="MAX(gain[checked_pct])") + "RETURN DIVIDE(hit + 0, SUM(trucks[repair]))",
            "0%",
        ),
        "By chance": ("MAX(gain[checked_pct]) / 100", "0%"),
    },
    "losses": {"Flagged": ("AVERAGE(losses[flagged_pct]) / 100", "0%")},
    "outages": {"Failures": ("SUM(outages[events])", "#,0")},
}
