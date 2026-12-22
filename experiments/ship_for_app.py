"""Writes the small file of ship readings that the app shows: one typical (median) value per year for every part. Run: python experiments/ship_for_app.py"""

import json
from pathlib import Path

import pandas as pd

import ship_test as ship

ROOT = Path(__file__).resolve().parents[1]
READINGS = {  # part of the 3D model: (column, words, unit, usual range from the ship's own data dictionary)
    "turbo": [("Exhaust_Gases", "Exhaust gas temperature", "°C", "150 to 390")],
    "cooler": [
        ("Air_Cooler_Inlet", "Air before the cooler", "°C", "18 to 40"),
        ("Air_Cooler_Outlet", "Air after the cooler", "°C", "18 to 40"),
        ("Charge_Air", "Charge air", "°C", "35 to 55"),
    ],
    "sea_pump": [
        ("Sea_Water", "Sea water pressure", "bar", "0.4 to 3.8"),
        ("Sea_Water_Outlet", "Sea water leaving", "°C", "up to 48"),
    ],
    "water_pump": [
        ("Fresh_Water", "Fresh water pressure", "bar", "0.4 to 3.0"),
        ("Fresh_Water_Outlet", "Fresh water leaving", "°C", "76 to 84"),
    ],
    "oil_filter": [
        ("Oil_Before_Filter", "Oil before the filter", "bar", "2.3 to 4.8"),
        ("Oil_After_Filter", "Oil after the filter", "bar", "2.0 to 4.2"),
    ],
    "oil_cooler": [("Oil_Inlet", "Oil entering", "°C", "45 to 60"), ("Oil_Outlet", "Oil leaving", "°C", "65 to 75")],
    "fuel": [("Fuel", "Fuel pressure", "bar", "1.2 to 2.4")],
    "air_bottles": [("Starting_Air", "Starting air pressure", "bar", "20 to 32")],
    "day_tank": [("Daily_Service_Tank", "Fuel in the tank", "gal", "75 to 200")],
    "clutch": [("Clutch", "Clutch pressure", "bar", "18 to 26")],
    "gearbox": [("Gearbox_Oil", "Gearbox oil pressure", "bar", "1.0 to 2.5")],
    "servo": [
        ("Servo_Piston", "Servo pressure", "bar", "23 to 35"),
        ("Propeller_Pitch", "Propeller pitch", "%", "-100 to 100"),
    ],
    "shaft": [("Shaft_RPM", "Shaft speed", "rpm", "115 to 207")],
    "thrust": [("Thrust_Bearing", "Bearing temperature", "°C", "up to 70")],
    "bearing1": [("Support_Bearing_1", "Bearing temperature", "°C", "up to 60")],
    "bearing2": [("Support_Bearing_2", "Bearing temperature", "°C", "up to 60")],
    "panel": [("Engine_RPM", "Engine speed", "rpm", "500 to 900")],
    **{f"head{i}": [(f"Cylinder_{i}", "Exhaust temperature", "°C", "120 to 390")] for i in range(1, 7)},
}
GENERATOR = [
    ("Oil_Pressure", "Oil pressure", "PSI", "40 to 88"),
    ("Fuel_Pressure", "Fuel pressure", "PSI", "25 to 45"),
    ("Exhaust_Temp", "Exhaust gas temperature", "°C", "220 to 360"),
]
BENCH = {
    "Air filter blocked": "filter",
    "Turbine worn": "turbo",
    "Air cooler dirty": "cooler",
    "Water pump fault": "sea_pump",
}

SECOND = {
    "turbo": ["Compressor fouled", "Turbine fouled"],
    "cooler": ["Air cooler blocked"],
    "fuel": ["Injection too early", "Injector nozzle blocked", "One weak cylinder", "Combustion too late"],
    **{f"head{i}": ["Exhaust valve closes early", "Cylinder leaks", "Low compression"] for i in range(1, 7)},
}


def tests():
    """Results of the two sets that were opened once: experiments/injector_test.py and unseen_engine_test.py."""
    t = pd.read_csv(ROOT / "experiments/injector_result.csv")
    blocked = t.run.str.contains("blocked")
    u = pd.read_csv(ROOT / "experiments/unseen_engine_result.csv")
    u["right"] = u.system == u.named_system
    m = pd.read_csv(ROOT / "experiments/marine_result.csv")
    told = pd.read_csv(ROOT / "experiments/fault_shortlist.csv").query("answer != 'cannot tell'")

    def count(d):
        return [int(d.alarm.sum()), int(d.right.sum()), len(d)]

    return dict(
        first=[int(m.alarm.sum()), int((m.named == m.fault).sum()), len(m), int(m.false_alarm.sum())],
        injector=[
            int((t.alarm & (t.cylinder == 3))[blocked].sum()),
            int(blocked.sum()),
            int(t.alarm[~blocked].sum()),
            int((~blocked).sum()),
        ],
        second=count(u),
        shortlist=[len(told), int(told.in_list.sum())],
        wear_wrong=[int(((u.named_system == "Wear") & ~u.right).sum()), int((u.system != "Wear").sum())],
        second_fault=int((u.fault == u.named).sum()),
        parts={p: [f, *count(u[u.fault.isin(f)])] for p, f in SECOND.items()},
    )


def yearly(d, rows):
    """The median reading of each year. Text and empty cells are left out."""

    def one(c):
        m = pd.to_numeric(d[c], errors="coerce").groupby(d.year).median().dropna()
        return {str(int(y)): round(float(v), 1) for y, v in m.items()}

    return [dict(words=w, unit=u, usual=r, value=one(c)) for c, w, u, r in rows]


if __name__ == "__main__":
    _, d = ship.main_engine()
    gap = ship.against_others(d).groupby(d.year).median().round(0).astype(int)
    parts = {k: yearly(d, rows) for k, rows in READINGS.items()}
    for side in ("port", "starboard"):
        g = pd.concat(
            [
                x.assign(year=int(y))
                for y, x in pd.read_excel(ROOT / f"data/ship/{side}_generator_2021_2025.xlsx", sheet_name=None).items()
            ]
        )
        parts[f"gen_{side}"] = yearly(g[pd.to_numeric(g.RPM, errors="coerce") > 1000], GENERATOR)
    runs = pd.read_csv(ROOT / "experiments/marine_result.csv").groupby("fault").alarm.agg(["sum", "size"])
    later = pd.read_csv(ROOT / "experiments/marine_names.csv").pipe(
        lambda t: (t.named == t.fault).groupby(t.fault).sum()
    )
    bench = {BENCH[f]: [f, int(r["sum"]), int(r["size"]), int(later[f])] for f, r in runs.iterrows()}
    out = dict(gap={str(y): r.tolist() for y, r in gap.iterrows()}, parts=parts, bench=bench, tests=tests())
    (ROOT / "src/noxprint/ship_data.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(gap, len(parts), "parts", bench)
