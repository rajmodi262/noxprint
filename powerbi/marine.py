"""Tables and pictures for the ship, real fault and downtime pages."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "business"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
import build_calculator as money
import marine_test as bench
import ship_test as ship

ROOT = Path(__file__).resolve().parents[1]

RED, CYAN, GREY, INK, DARK = "%23ff5a3c", "%2343d6e6", "%239fb4c0", "%23eaf2f6", "%23223642"


def label(x, y, s, size=15, c=GREY, anchor="middle", weight=400):
    return f"<text x='{x:.0f}' y='{y:.0f}' font-size='{size}' font-weight='{weight}' fill='{c}' text-anchor='{anchor}'>{s}</text>"


SPOTS = json.loads((ROOT / "powerbi/pictures/ship_spots.json").read_text())


def AT(scene, name):
    return (SPOTS[scene][name][0] * 1280, SPOTS[scene][name][1] * 720)  # a page is 1280 by 720


def engine_rows(gap):
    """One drawing per year, laid over the X-ray picture: every cylinder glows by its gap to the other five."""
    out, last = [], None
    for year, g in gap.round(0).iterrows():
        s = ""
        for i, v in enumerate(g):
            moved = last is not None and abs(v - last.iloc[i]) >= 10
            (x, y), c, n, r = (
                AT("xray", f"Cylinder {i + 1}"),
                RED if moved else CYAN,
                "r" if moved else "c",
                14 + min(abs(v), 30) * 1.1,
            )
            s += (
                f"<path d='M{x:.0f} 84V{y:.0f}' stroke='{c}' stroke-width='{r / 2:.0f}' opacity='.16'/><path d='M{x:.0f} 84V{y:.0f}' stroke='{c}' stroke-width='1.5' opacity='.9'/>"
                f"<circle class='p' style='animation-delay:{-0.4 * i:.1f}s' cx='{x:.0f}' cy='{y:.0f}' r='{r * 1.7:.0f}' fill='url(%23{n})'/><circle cx='{x:.0f}' cy='{y:.0f}' r='5' fill='{INK}'/>"
                + label(x, 72, f"{v:+.0f}°", 27, INK, weight=600)
                + label(x, 36, i + 1, 14)
            )
        out.append(dict(year=str(year), drawing=s))
        last = g
    return pd.DataFrame(out)


def bench_rows():
    """One strip per run: grey is the held-back normal part, then the fault; red is above the alarm limit."""
    runs, result, rows = bench.load(), pd.read_csv(ROOT / "experiments/marine_result.csv"), []
    for i, r in enumerate(runs):
        size, q, y, s = bench.scale(runs[:i] + runs[i + 1 :]), result.iloc[i], 18, ""
        held, after = bench.pairs(r["held"], size), bench.pairs(r["after"], size)
        for x0, part in ((238 - 5 * len(held), held), (242, after)):
            for j, v in enumerate(part):
                h = min(v / q.limit, 2.6) * 10
                s += f"<rect x='{x0 + j * 5}' y='{y + 10 - h:.1f}' width='4' height='{h:.1f}' fill='{RED if v > q.limit else GREY if part is held else CYAN}'/>"
        s += label(4, y + 8, f"{r['fault']}, {r['load']}%25", 15, INK, "start") + label(
            500,
            y + 8,
            f"{q.minutes_to_alarm:.0f} min" if q.alarm else "not found",
            15,
            INK if q.alarm else RED,
            "end",
            600,
        )
        rows.append(
            dict(
                run=i,
                fault=r["fault"],
                alarm=int(q.alarm),
                named_right=int(q.named == q.fault),
                strip=s,
            )
        )
    return pd.DataFrame(rows)


def part_rows(b):
    """What the method did with each fault, written next to the part that was damaged."""
    out, side = (
        [],
        {
            "Air filter blocked": (52, 34),
            "Turbine worn": (84, -62),
            "Air cooler dirty": (-62, 92),
            "Water pump fault": (-72, 104),
        },
    )
    for fault, g in b.groupby("fault"):
        (x, y), (dx, dy) = AT("parts", fault), side[fault]
        c, u, w = CYAN if g.alarm.mean() > 0.5 else RED, x + dx, y + dy
        s = (
            f"<circle class='p' cx='{x:.0f}' cy='{y:.0f}' r='62' fill='url(%23{'c' if c == CYAN else 'r'})'/><circle cx='{x:.0f}' cy='{y:.0f}' r='7' fill='none' stroke='{INK}' stroke-width='2'/><path d='M{x:.0f} {y:.0f}L{u:.0f} {w - 24:.0f}' stroke='{INK}' opacity='.7'/>"
            + f"<rect x='{u - 8:.0f}' y='{w - 20:.0f}' width='150' height='70' rx='4' fill='%23050b10' opacity='.62'/>"
            + label(u, w, fault, 16, INK, "start", 600)
            + label(u, w + 22, f"found {g.alarm.sum()} of {len(g)}", 15, c, "start", 600)
            + label(u, w + 42, f"named {g.named_right.sum()} of {len(g)}", 13, GREY, "start")
        )
        out.append(dict(part=fault, drawing=s))
    return pd.DataFrame(out)


def engine_tests():
    """One row per engine. Full bar: the result under rules written first. Open ring: after changes made later."""
    t = pd.read_csv(ROOT / "experiments/all_engines.csv")
    out = []
    for i, r in t.iterrows():
        y, c, x = 22, CYAN if r.first_rule == "Pass" else RED, lambda v: 470 + v * 3.6
        s = (
            label(0, y, r.engine, 18, INK, "start", 600)
            + label(0, y + 21, f"{r.about}. {r.faults}.", 13, anchor="start")
            + label(470, y - 12, r.tested.replace("%", "%25"), 13, anchor="start")
            + f"<rect x='470' y='{y - 2}' width='360' height='12' rx='6' fill='{DARK}'/><rect x='470' y='{y - 2}' width='{r.first_pct * 3.6:.0f}' height='12' rx='6' fill='{c}'/>"
            + label(470, y + 28, f"{r.first_rule}: {r.first_words}".replace("%", "%25"), 14, INK, "start", 600)
        )
        if pd.notna(r.later_pct):
            s += (
                f"<circle cx='{x(r.later_pct):.0f}' cy='{y + 4}' r='9' fill='none' stroke='{INK}' stroke-width='3'/>"
                + label(590, y + 28, "Later: " + r.later_words.replace("%", "%25"), 13, anchor="start")
            )
        s += f"<circle cx='884' cy='{y - 1}' r='6' fill='{CYAN if r.also_rule == 'Pass' else RED}'/>" + label(
            900, y + 4, f"{r.also_rule}. {r.also}".replace("%", "%25"), 14, INK, "start"
        )
        out.append(dict(key=r.engine, svg=s))
    return pd.DataFrame(out)


def NOX_X(v):
    return 330 + 560 * np.log10(v / 0.4) / np.log10(12 / 0.4)  # log scale from 0.4 to 12 g/kg


def mtu_rows():
    """One row per engine model, from official type tests."""
    t = pd.read_csv(ROOT / "experiments/mtu_engines.csv").rename(columns=dict(ratio="g_per_kg"))
    out = []
    for i, r in t.iterrows():
        y, short = 0, r.tier.split(" (")[0]
        s = (
            label(0, y + 5, r.model, 15, INK, "start", 600)
            + label(150, y + 5, short + (" with NOx catalyst" if r.scr else ""), 13, anchor="start")
            + f"<path d='M330 {y}H890' stroke='{DARK}'/>"
        )
        if not r.scr:
            s += f"<circle cx='{NOX_X(r.g_per_kg):.0f}' cy='{y}' r='7' fill='{CYAN}'/>" + label(
                NOX_X(r.g_per_kg) + 14, y + 5, f"{r.g_per_kg:.1f}", 13, INK, "start"
            )
        out.append(dict(key=i + 1, svg=s))
    return pd.DataFrame(out)


def raw():
    """The ship's records as they were typed: one table for the main engine, one for the two generators."""

    def book(name):
        return pd.read_excel(ROOT / f"data/ship/{name}.xlsx", sheet_name=None).items()

    main = pd.concat([x.assign(year=y) for y, x in book("main_engine_2022_2025")])
    both = pd.concat(
        [x.assign(side=s, year=y) for s in ("port", "starboard") for y, x in book(f"{s}_generator_2021_2025")]
    )
    keep = ["RPM", "kW", "Oil_Pressure", "Fuel_Pressure", "Exhaust_Temp", "Battery_Voltage"]
    return dict(
        ship_rounds=main[["year", "Date", "Time", "Engine_RPM", *ship.CYL]].rename(columns=str.lower),
        generator_rounds=both[["side", "year", "Date", "Time", *keep]].rename(columns=str.lower),
    )


def drawings(gap):
    """gap: the middle temperature gap of each cylinder for each year, from the database."""
    runs = bench_rows()
    return {
        "ship year": engine_rows(gap).set_axis(["key", "svg"], axis=1),
        "bench run": runs[["run", "strip"]].set_axis(["key", "svg"], axis=1),
        "bench part": part_rows(runs).set_axis(["key", "svg"], axis=1),
        "engine test": engine_tests(),
        "mtu": mtu_rows(),
    }


HEAD = (
    "\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {} {}'><g font-family='Segoe UI'>"
)
NUMBERS = "VAR n = SELECTEDVALUE(fleet[generators], 100) VAR c = SELECTEDVALUE(hour_cost[cost_per_hour], 500) VAR p = SELECTEDVALUE(prevented[prevented_pct], 30) / 100 RETURN "
COST = f"n * {money.FAILURES} / {money.GENERATORS * money.YEARS} * {money.HOURS_OUT}"
GLOW = (
    "<defs>"
    + "".join(
        f"<radialGradient id='{n}'><stop offset='0' stop-color='{c}' stop-opacity='.95'/><stop offset='.35' stop-color='{c}' stop-opacity='.45'/><stop offset='1' stop-color='{c}' stop-opacity='0'/></radialGradient>"
        for n, c in (("c", CYAN), ("r", RED))
    )
    + "</defs><style>@media (prefers-reduced-motion:no-preference){.p{animation:p 2.4s ease-in-out infinite}@keyframes p{50%25{opacity:.35}}}</style>"
)


TEST = pd.read_csv(ROOT / "experiments/mtu_engines.csv").query("model == '20V4000G94S'").set_index("scr").ratio
LOST = f"VAR p = SELECTEDVALUE(loss[points_lost], 5) VAR v = {TEST[True]:.4f} + p / 100 * {TEST[False]:.4f} RETURN "
TICKS = "".join(
    f"<path d='M{NOX_X(v):.0f} 40V500' stroke='{DARK}' stroke-dasharray='2 6'/>" + label(NOX_X(v), 520, f"{v:g}", 13)
    for v in (0.5, 1, 2, 5, 10)
)
LINE = f"<path d='M{NOX_X(0.5942):.0f} 34V500' stroke='{RED}' stroke-width='2' stroke-dasharray='6 4'/>" + label(
    NOX_X(0.5942), 26, "truck limit 0.59", 13, INK
)


def stacked(table, order, drawing, top, step):
    """The rows that the filters leave, one under the other."""
    return f"""" & CONCATENATEX({table}, "<g transform='translate(0 " & ({top} + {step} * (RANKX({table}, {table}[{order}], , ASC) - 1)) & ")'>" & {table}[{drawing}] & "</g>") & "</g></svg>\""""


MEASURES = {
    "engine_tests": {"Scoreboard": (HEAD.format(1240, 540) + stacked("engine_tests", "place", "drawing", 0, 60), "")},
    "mtu": {
        "NOx lines": (
            LOST
            + HEAD.format(930, 530)
            + TICKS
            + LINE
            + '" & IF(MAX(mtu[scr]) = 1, "'
            + f"<circle cx='\" & FORMAT(330 + 560 * LOG10(v / 0.4) / LOG10(30), \"0\") & \"' cy='58' r='10' fill='{RED}'/><circle cx='{NOX_X(TEST[True]):.0f}' cy='58' r='10' fill='none' stroke='{INK}' stroke-width='3'/>"
            + '", "") & "'
            + stacked("mtu", "place", "drawing", 58, 24),
            "",
        )
    },
    "loss": {"New level": (LOST + "v", "0.00"), "Rise": (LOST + f"v / {TEST[True]:.4f} - 1", "+0%;-0%;0%")},
    "ship_years": {
        "Cylinder picture": (
            "VAR y = MAX(ship_years[year]) RETURN "
            + HEAD.format(1280, 720)
            + GLOW
            + '" & CALCULATE(MAX(ship_years[drawing]), ship_years[year] = y) & "</g></svg>"',
            "",
        )
    },
    "ship_trend": {"Gap to the others": ("AVERAGE(ship_trend[gap_c])", "0.0")},
    "bench": {
        "Strips": (
            HEAD.format(510, 490)
            + label(4, 18, "Run and engine load", 14, anchor="start")
            + label(234, 18, "Normal", 14, anchor="end")
            + label(246, 18, "Fault running", 14, anchor="start")
            + label(500, 18, "Alarm after", 14, anchor="end")
            + f"<path d='M240 26V482' stroke='{INK}' stroke-dasharray='3 5'/>"
            + stacked("bench", "run", "strip", 34, 34),
            "",
        )
    },
    "bench_parts": {
        "Part picture": (
            HEAD.format(1280, 720)
            + GLOW
            + """" & CONCATENATEX(bench_parts, "<g opacity='" & IF(bench_parts[part] IN VALUES(bench[fault]), "1", "0.15") & "'>" & bench_parts[drawing] & "</g>") & "</g></svg>\"""",
            "",
        )
    },
    "fleet": {
        "Hours out per year": (NUMBERS + COST, "#,0"),
        "Cost per year": (NUMBERS + COST + " * c", "#,0"),
        "Saving per year": (NUMBERS + COST + " * c * p", "#,0"),
        "Worth per generator": (NUMBERS + COST + " * c * p / n", "#,0"),
        "Shown": (
            NUMBERS
            + '"Shown: " & n & " generators, " & FORMAT(c, "#,0") & " per hour, " & FORMAT(p, "0%") & " prevented"',
            "",
        ),
    },
}
IMAGES = {"Cylinder picture", "Strips", "Part picture", "Scoreboard", "NOx lines"}
