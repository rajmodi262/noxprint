"""Tables and moving drawings for the pages Break it, Used or not and Guess, and for parts of other pages.

A drawing is one SVG picture that DAX puts together, so it needs no add-on. People who switch off animations in
Windows see it standing still.
"""

import sys
import warnings

import numpy as np
import pandas as pd
from marine import CYAN, DARK, GREY, HEAD, INK, RED, ROOT, label

sys.path.insert(0, str(ROOT / "src"))
from noxprint import analyse, features

AMBER = "%23ffb454"
COLOURS = {"Used": CYAN, "Tried, then dropped": AMBER, "Not used": RED}


def moving(css):
    return f"<style>@media (prefers-reduced-motion:no-preference){{{css}}}</style>"


# ---- Guess ----
WORDS = dict(
    zip(features.CLASSES, ("Nothing is wrong", "The catalyst got weaker", "The sensor drifts", "The sensor is stuck"))
)
# Trips of the sealed test. Chosen by hand so that NOxPrint is wrong in some of them.
CASES = [
    ("GCEXH0504LAV_227__GCEXH0504LAV_227", "less NOx removed", 10),
    ("HFMXH06.7P4A_20220803__HFMXH06.7P4A_20220803", "sensor drift", 10),
    ("JDDXH14.8EAD_F0101__JDDXH14.8EAD_F0101", "healthy", 0),
    ("HCEXH0540LAX_250__HCEXH0540LAX_250", "sensor stuck", 0),
    ("JPCRH12.9M01_PCR18V01T2__JPCRH12.9M01_PCR18V01T2", "less NOx removed", 10),
    ("GDDXH12.8FED_F0101__GDDXH12.8FED_F0101", "sensor drift", 10),
    ("GNVXH07570SB_1__GNVXH07570SB_1-20210803", "healthy", 0),
    ("JNVXH07570SA_1NVX46304__JNVXH07570SA_1NVX46304", "less NOx removed", 5),
]


def line(x, y, most=240):
    keep = slice(None, None, len(x) // most + 1)
    return "M" + "L".join(f"{a:.0f} {b:.0f}" for a, b in zip(x[keep], y[keep]))


def case_rows():
    model, out = analyse.load_model(), []
    for i, (name, kind, size) in enumerate(CASES):
        trip = pd.read_parquet(next((ROOT / "data/cache").glob(f"*/{name}.parquet")))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            r = analyse.analyse(trip, model, kind, size)
            split = round(r["split_h"] * 3600)
            first = features.window_table(trip).iloc[: len(r["normal_h"])]
            second = features.window_table(
                features.inject(trip.iloc[split:].reset_index(drop=True), kind, size, r["reference"])
            )
        end = r["now_h"][-1]

        def x(h):
            return 60 + 700 * np.asarray(h) / end

        def times(v):
            return 150 - 85 * np.clip(np.log10(np.maximum(v, 1e-4) / r["normal_median"]), -1.4, 1.4)

        def same(w):
            return 380 - 70 * w.same.to_numpy()

        half = float(x(r["split_h"]))
        alarm = "".join(f"M{v:.0f} 282h3" for v in np.unique(np.round(x(r["flag_h"][r["flagged"]]) / 3) * 3))
        said = WORDS[r.get("kind", "healthy")]
        drawing = (
            f"<rect x='{half:.0f}' y='20' width='{760 - half:.0f}' height='365' fill='%23eaf2f6' opacity='.05'/>"
            f"<path d='M60 150H760' stroke='{GREY}' stroke-dasharray='3 5'/>"
            + "".join(
                f"<path d='M60 {150 - 85 * np.log10(v):.0f}H760' stroke='{DARK}'/>"
                + label(52, 154 - 85 * np.log10(v), t, 12, anchor="end")
                for v, t in ((10, "10 x"), (1, "usual"), (0.1, "0.1 x"))
            )
            + label(60, 14, "NOx for the fuel burnt, against this engine's usual level", 13, INK, "start")
            + label(60, 302, "Share of readings that repeat the one before", 13, INK, "start")
            + label(52, 314, "100%25", 12, anchor="end")
            + label(52, 384, "0", 12, anchor="end")
            + label((60 + half) / 2, 404, "First half: the engine shows what is usual", 13)
            + label((760 + half) / 2, 404, "Second half: what happened here?", 13, INK)
            + f"<g fill='none' stroke-width='2'><path d='{line(x(r['normal_h']), times(r['normal_ratio']))}' stroke='{GREY}'/>"
            f"<path class='t' d='{line(x(r['now_h']), times(r['now_ratio']))}' stroke='{INK}'/>"
            f"<path d='{line(x(r['normal_h']), same(first))}' stroke='{GREY}'/>"
            f"<path class='t' d='{line(x(r['now_h']), same(second))}' stroke='{INK}'/></g>"
        )
        out.append(
            dict(
                trip=i + 1,
                truth=WORDS[kind],
                said=said,
                right=int(said == WORDS[kind]),
                size={"less NOx removed": f", {size} points", "sensor drift": f", {size} ppm per hour"}.get(kind, ""),
                alarm_path=alarm or "M0 0",
                drawing=drawing,
            )
        )
    return pd.DataFrame(out)


# ---- Used or not ----
INVENTORY = {
    "Data": [
        ("Truck engines on the road, EPA", 0, "The only open NOx data, one reading per second"),
        ("Damaged marine test engine", 0, "13 runs with real damage and 2 with a blocked injector"),
        ("Second marine diesel, L6160", 0, "Used with a warning: far fewer rows than its paper says"),
        ("Ship Gloria, main engine and generators", 0, "Real service, but no repair records"),
        ("Petrol test engine, Linköping", 0, "18 runs with sensor errors"),
        ("Scania fleet, 5,045 trucks", 0, "Real repairs of one unnamed part"),
        ("Generator failures in the US", 0, "What an outage lasts, for the cost page"),
        ("mtu type tests, EPA", 0, "Only for the normal NOx level of 16 models"),
        ("EngineFaultDB", 1, "No time and no run number, so no engine has its own past"),
        ("Running data of an mtu engine", 2, "No open data was found"),
        ("Data of a customer", 2, "Nobody was asked for any"),
    ],
    "Readings": [
        ("Warm driving", 0, "The catalyst works only when it is warm"),
        ("Negative NOx readings, 6.5%", 0, "Deleting them would raise every average"),
        ("Cold driving", 0, "Only as a stand-in for the missing sensor before the catalyst"),
        ("Impossible 1,775 °C readings", 0, "Tested: without them no result changes"),
        ("Copied recordings", 1, "One truck and six recall files were in the data twice"),
        ("Invented decimals", 1, "The simulation gave itself away. All readings are now whole ppm"),
        ("Seconds during filter cleaning", 2, "The exhaust is far too hot to compare"),
        ("Seconds of analyser checks", 2, "The sensor measures test gas, not the engine"),
        ("Seconds with a missing value", 2, "Nothing is filled in"),
    ],
    "Methods": [
        ("Own normal of each engine", 0, "The main idea. Alone it finds 32% of 5-point losses"),
        ("Gradient boosting", 0, "The frozen model: 57% on engines it had never seen"),
        ("Cold-Start Key", 0, "Estimates how much NOx the engine makes"),
        ("Comparison with 146 engines", 0, "Sees a fault that was there from the start"),
        ("Fixed limit", 0, "Only to compare with: it finds 6%"),
        ("Random forest", 1, "Better in practice, 56 against 51%, but tried after the freeze"),
        ("First forecast", 1, "Worse than repeating the last half hour"),
        ("Gaussian process", 1, "47% in practice, and weak on stuck sensors"),
        ("Logistic regression", 1, "25% in practice"),
        ("Isolation forest", 1, "5% in practice: it learns without fault examples"),
        ("NOx follows CO2, a feature", 1, "Simulated losses follow CO2 too neatly"),
    ],
    "Tools": [
        ("Python", 0, "Loader, model, tests and the desktop app"),
        ("PostgreSQL", 0, "Cleans the data, feeds this report and answers 22 questions"),
        ("Power BI", 0, "This report. The drawings are DAX, without add-ons"),
        ("Blender", 0, "The 3D engines"),
        ("GNU Octave", 0, "Runs the MATLAB code"),
        ("Excel", 0, "The cost calculator"),
        ("Four files at once", 1, "Slower: 5.9 seconds instead of 4.3 for 32 trips"),
        ("MATLAB itself", 2, "The code is written for it, but has run only in Octave"),
        ("Cloud or internet", 2, "Every recording stays on the computer"),
        ("Power BI add-ons", 2, "The report works without installing anything"),
    ],
}


def inventory_rows():
    out = []
    for kind, items in INVENTORY.items():
        for i, (item, status, why) in enumerate(items):
            word, c = list(COLOURS.items())[status]
            safe = why.replace("%", "%25")
            s = label(0, 18, item.replace("%", "%25"), 16, INK, "start", 600) + label(0, 36, safe, 12, anchor="start")
            end = (800, 620, 470)[status]
            s += (
                f"<path d='M440 22H{end}' stroke='{c}' stroke-width='9' opacity='.16' stroke-linecap='round'/>"
                f"<path d='M440 22H{end}' stroke='{c}' stroke-width='2.5'/><circle cx='440' cy='22' r='5' fill='{c}'/>"
            )
            if status == 0:
                s += f"<circle class='run' cx='0' cy='22' r='4.5' fill='{INK}' style='animation-delay:-{i * 0.37:.2f}s'/>"
            else:  # a cut cable
                s += f"<path class='cut' d='M{end + 4} 14l7 6M{end + 4} 22h10M{end + 4} 30l7 -6' stroke='{c}' stroke-width='2.5'/>"
                s += f"<path d='M{end + 60} 22H800' stroke='{DARK}' stroke-width='2.5' stroke-dasharray='2 7'/>"
            out.append(dict(kind=kind, item=item, status=word, why=why, place=i, drawing=s))
    return pd.DataFrame(out)


def tables():
    return dict(
        puzzles=case_rows(),
        guesses=pd.DataFrame(dict(guess=list(WORDS.values()), place=range(1, 5))),
        inventory=inventory_rows(),
    )


# ---- DAX drawings ----
ROUTE = "M570 372L200 372C185 372 180 392 160 396L120 397C40 395 32 345 45 265C58 190 100 178 195 178L390 178"
OUT = "M390 178L575 178C640 176 655 130 656 76L656 -20"
DOTS, REMOVED = 60, 95


def break_it():
    """The engine of the first page. Dots behind the catalyst follow the arithmetic: 95% removed, minus the chosen loss."""
    css = (
        ".a{animation:go 5s linear infinite}.b{animation:go 4s linear infinite}@keyframes go{from{offset-distance:0%25}to{offset-distance:100%25}}"
        ".f{animation:fire 1.8s linear infinite}@keyframes fire{0%25,14%25,100%25{opacity:0}5%25{opacity:1}}"
        ".p{animation:pulse 1.6s ease-in-out infinite}@keyframes pulse{50%25{opacity:.25}}"
        ".s{animation:slide 4s linear infinite}@keyframes slide{to{transform:translateX(-104px)}}"
    )

    def dot(k, path, cls, t):
        return f"<circle class='{cls}' r='3.2' cy='{(k * 7) % 23 - 11}' style='offset-path:path(&quot;{path}&quot;);animation-delay:-{t * k / DOTS:.2f}s'/>"

    before = f"<g fill='{AMBER}'>" + "".join(dot(k, ROUTE, "a", 5) for k in range(0, DOTS, 2)) + "</g>"
    # 37 and 60 have no common factor, so the dots that stay amber are spread over the whole pipe
    after = (
        f"CONCATENATEX(GENERATESERIES(0, {DOTS - 1}), \"<circle class='b' r='3.2' cy='\" & (MOD([Value] * 7, 23) - 11) & \"' fill='\" & "
        f'IF(MOD([Value] * 37, {DOTS}) < n, "{AMBER}", "{CYAN}") & "\' style=\'offset-path:path(&quot;{OUT}&quot;);animation-delay:-" & FORMAT([Value] * 4 / {DOTS}, "0.00", "en-US") & "s\'/>", "")'
    )
    fires = "".join(
        f"<ellipse class='f' cx='{x}' cy='418' rx='11' ry='30' fill='{AMBER}' style='animation-delay:{0.3 * order:.1f}s'/>"
        for x, order in zip((152, 232, 314, 392, 470, 548), (0, 4, 2, 5, 1, 3))
    )

    def wave(rise):
        return "M" + "L".join(f"{x * 4} {40 - rise * x + 6 * np.sin(x * 2 * np.pi / 13):.0f}" for x in range(53))

    return (
        'VAR f = SELECTEDVALUE(detection[fault], "Nothing added") VAR size = CALCULATE(MAX(detection[size]), detection[fault] = f) '
        'VAR weak = LEFT(f, 8) = "Catalyst" VAR drift = LEFT(f, 13) = "Sensor drifts" VAR stuck = f = "Sensor stuck" '
        f"VAR n = ROUND({DOTS} * ({100 - REMOVED} + IF(weak, size, 0)) / 100, 0) RETURN "
        + HEAD.format(1280, 720)
        + moving(css)
        + before
        + fires
        + '" & '
        + after
        + f" & IF(weak, \"<rect class='p' x='196' y='120' width='300' height='118' rx='50' fill='none' stroke='{RED}' stroke-width='5'/>\", \"\")"
        + f" & IF(drift || stuck, \"<circle class='p' cx='545' cy='142' r='24' fill='none' stroke='{RED}' stroke-width='5'/>\", \"\")"
        + f" & \"<path d='M551 168L596 212' stroke='{GREY}'/><svg x='584' y='212' width='108' height='74'><rect width='108' height='74' rx='6' fill='%23050b10' stroke='\" & IF(drift || stuck, \"{RED}\", \"{CYAN}\") & \"'/>"
        + f'<g class=\'" & IF(stuck, "", "s") & "\'><path fill=\'none\' stroke=\'{INK}\' stroke-width=\'2\' d=\'" & SWITCH(TRUE(), stuck, "M0 40H212", drift, "{wave(0.45)}", "{wave(0)}") & "\'/></g></svg>'
        + "\" & \"<text x='638' y='306' font-size='13' text-anchor='middle' fill='%239fb4c0'>\" & SWITCH(TRUE(), stuck, \"the reading is frozen\", drift, \"the reading creeps up\", \"what the sensor says\") & \"</text>"
        + label(24, 40, '" & n & "', 44, AMBER, "start", 600)
        + label(84, 24, f"of {DOTS} NOx dots pass the catalyst", 14, INK, "start")
        + label(84, 42, "in this drawing", 12, anchor="start")
        + '</g></svg>"'
    )


def alarms():
    """Three bars of 50 lights for the fault chosen on the first page."""
    rows = ""
    for i, (name, c) in enumerate((("NOxPrint", RED), ("Own normal only", AMBER), ("Fixed limit", CYAN))):
        y = 30 + 84 * i
        v = f'CALCULATE(AVERAGE(detection[flagged_pct]), detection[method] = "{name}", detection[fault] = f)'

        def lights(test):
            return f'CONCATENATEX(FILTER(GENERATESERIES(0, 49), [Value] * 2 {test} {v}), "M" & ([Value] * 9 + 4) & " {y + 16}v24", "")'

        rows += (
            f" & \"{label(0, y, name, 17, INK, 'start', 600)}<path d='\" & {lights('>=')} & \"' stroke='{DARK}' stroke-width='5'/>"
            f"<path class='p' d='\" & {lights('<')} & \"' stroke='{c}' stroke-width='5' style='animation-delay:{i * 0.3}s'/>"
            f"<text x='470' y='{y + 40}' font-size='40' font-weight='600' fill='{INK}'>\" & FORMAT({v}, \"0\") & \"%25</text>\""
        )
    css = ".p{animation:glow 2.4s ease-in-out infinite}@keyframes glow{50%25{opacity:.65}}"
    return (
        'VAR f = SELECTEDVALUE(detection[fault], "Nothing added") RETURN '
        + HEAD.format(560, 262)
        + moving(css)
        + '"'
        + rows
        + ' & "</g></svg>"'
    )


def cables():
    css = (
        ".run{animation:run 2.6s linear infinite}@keyframes run{from{transform:translateX(440px)}to{transform:translateX(800px)}}"
        ".cut{animation:spark 1.7s steps(2,jump-none) infinite}@keyframes spark{50%25{opacity:.2}}"
        ".core{animation:core 3s ease-in-out infinite}@keyframes core{50%25{opacity:.55}}"
    )
    rows = "FILTER(inventory, inventory[kind] = k)"
    return (
        'VAR k = SELECTEDVALUE(inventory[kind], "Data") VAR n = COUNTROWS(FILTER(inventory, inventory[kind] = k)) VAR used = COUNTROWS(FILTER(inventory, inventory[kind] = k && inventory[status] = "Used")) + 0 RETURN '
        + HEAD.format(900, 490)
        + moving(css)
        + f"<rect class='core' x='800' y='0' width='96' height='484' rx='14' fill='{CYAN}' opacity='.3'/><rect x='806' y='6' width='84' height='472' rx='10' fill='%23050b10' stroke='{CYAN}'/>"
        + label(848, 226, '" & used & "', 46, INK, weight=600)
        + label(848, 250, 'of " & n & "', 15)
        + label(848, 272, "are used", 15)
        + '" & CONCATENATEX('
        + rows
        + f', "<g transform=\'translate(0 " & (44 * (RANKX({rows}, inventory[place], , ASC) - 1)) & ")\'>" & inventory[drawing] & "</g>", "", inventory[place]) & "</g></svg>"'
    )


def cleaning():
    """One row per cleaning step: how much of the bar stays blue is how many rows went through."""
    css = ".go{animation:go 3s linear infinite}@keyframes go{from{transform:translateX(0)}to{transform:translateX(470px)}}"
    return (
        HEAD.format(500, 570)
        + moving(css)
        + '" & CONCATENATEX(sql_steps, VAR w = ROUND(480 * DIVIDE(sql_steps[rows_out], sql_steps[rows_in]), 0) VAR c = IF(sql_steps[rows_less] = 0, "'
        + GREY
        + '", IF(sql_steps[what] = "Dropped", "'
        + RED
        + '", "'
        + AMBER
        + '")) RETURN "<g transform=\'translate(0 " & (sql_steps[step] - 1) * 80 + 8 & ")\'>'
        + label(0, 14, '" & sql_steps[data] & "', 15, INK, "start", 600)
        + label(
            480,
            14,
            '" & FORMAT(sql_steps[rows_in], "#,0") & " rows in, " & FORMAT(sql_steps[rows_out], "#,0") & " out',
            13,
            INK,
            "end",
        )
        + f"<rect y='24' width='480' height='12' rx='3' fill='\" & c & \"' opacity='.75'/><rect y='24' width='\" & w & \"' height='12' rx='3' fill='{CYAN}'/>".replace(
            '\\"', '"'
        )
        + f"<svg width='\" & w & \"' height='60'><circle class='go' cx='5' cy='30' r='3' fill='{INK}' style='animation-delay:-\" & sql_steps[step] * 0.4 & \"s'/></svg>".replace(
            '\\"', '"'
        )
        + label(
            0,
            54,
            '" & sql_steps[what] & ": " & LOWER(LEFT(sql_steps[why], 1)) & MID(sql_steps[why], 2, 200) & "',
            12,
            GREY,
            "start",
        )
        + '</g>", "", sql_steps[step]) & "</g></svg>"'
    )


PICK = "VAR t = SELECTEDVALUE(puzzles[trip], 1) VAR g = IF(ISFILTERED(guesses[guess]), SELECTEDVALUE(guesses[guess])) "


def CASE(c):
    return f"CALCULATE(MAX(puzzles[{c}]), puzzles[trip] = t)"


def trip_picture():
    css = ".t{stroke-dasharray:4000;animation:draw 5s linear}@keyframes draw{from{stroke-dashoffset:4000}to{stroke-dashoffset:0}}"
    return (
        PICK
        + "RETURN "
        + HEAD.format(780, 412)
        + moving(css)
        + f'" & {CASE("drawing")} & IF(ISBLANK(g), "", "<path d=\'" & {CASE("alarm_path")} & "\' stroke=\'{RED}\' stroke-width=\'12\'/>{label(770, 268, "red: NOxPrint raised the alarm", 13, INK, "end")}") & "</g></svg>"'
    )


def verdict():
    css = ".q{animation:beat 1.8s ease-in-out infinite}@keyframes beat{50%25{opacity:.35}}"

    def row(y, head, value, good):
        return (
            f"\"<circle cx='22' cy='{y + 8}' r='15' fill='\" & IF({good}, \"{CYAN}\", \"{RED}\") & \"'/><path fill='none' stroke='%2303070b' stroke-width='4' d='\" & IF({good}, \"M14 {y + 8}l6 7l11 -13\", \"M15 {y + 1}l14 14m0 -14l-14 14\") & \"'/>"
            + label(52, y, head, 14, anchor="start")
            + label(52, y + 22, f'" & {value} & "', 19, INK, "start", 600)
            + '"'
        )

    return (
        PICK
        + f"VAR truth = {CASE('truth')} VAR said = {CASE('said')} RETURN "
        + HEAD.format(440, 300)
        + moving(css)
        + '" & IF(ISBLANK(g), "'
        + f"<text class='q' x='220' y='190' font-size='190' font-weight='600' text-anchor='middle' fill='{AMBER}'>?</text>"
        + label(220, 250, "Choose one of the four answers", 17, INK)
        + label(220, 276, "The truth appears here", 14)
        + '", "'
        + label(0, 24, "The truth", 14, anchor="start")
        + label(0, 56, '" & truth & "', 27, AMBER, "start", 600)
        + label(
            0,
            80,
            f'" & IF(truth = "{WORDS["healthy"]}", "Nothing was added to this trip", "Added by simulation to a real trip" & {CASE("size")}) & "',
            14,
            anchor="start",
        )
        + '" & '
        + row(126, "You said", "g", "g = truth")
        + " & "
        + row(196, "NOxPrint said", "said", "said = truth")
        + ' & "'
        + label(
            0,
            272,
            '" & SWITCH(TRUE(), g = truth && said <> truth, "You beat NOxPrint.", g = truth, "You both got it.", said = truth, "NOxPrint wins this one.", "This one fooled you both.") & "',
            21,
            INK,
            "start",
            600,
        )
        + '") & "</g></svg>"'
    )


def three_cylinders():
    """Flames of the marine engine: smaller where the peak pressure is lower than usual."""
    css = ".h{transform-box:fill-box;transform-origin:50%25 100%25;animation:burn .9s ease-in-out infinite}@keyframes burn{50%25{transform:scale(.9,.82)}}"
    s = (
        'VAR k = SELECTEDVALUE(injector[kind], "Two holes blocked") RETURN '
        + HEAD.format(360, 246)
        + moving(css)
        + label(0, 16, 'State: " & LOWER(k) & "', 14, INK, "start", 600)
        + '"'
    )
    for c in (1, 2, 3):
        x, v = (
            60 + 120 * (c - 1),
            f'CALCULATE([Peak pressure change], injector[cylinder] = "Cylinder {c}", injector[kind] = k)',
        )
        s += (
            f" & \"<rect x='{x - 42}' y='34' width='84' height='146' rx='6' fill='%23050b10' stroke='\" & IF({v} < -3.3, \"{RED}\", \"{GREY}\") & \"' stroke-width='2'/>"
            f"<rect x='{x - 38}' y='140' width='76' height='36' fill='%23587079'/><path d='M{x - 38} 149h76M{x - 38} 157h76' stroke='%2303070b' stroke-width='2'/>"
            f"<g transform='translate({x} 138) scale(\" & FORMAT(MIN(1.02, MAX(0.15, 0.72 + 0.032 * {v})), \"0.00\", \"en-US\") & \")'><path class='h' style='animation-delay:-{0.3 * c:.1f}s' d='M0 0C-42 -22 -24 -50 0 -98C24 -50 42 -22 0 0' fill='{AMBER}'/><path d='M0 0C-18 -10 -10 -26 0 -50C10 -26 18 -10 0 0' fill='{INK}'/></g>"
            + label(x, 204, f'" & FORMAT({v}, "+0.0;-0.0;0.0") & "%25', 19, INK, weight=600)
            + label(x, 222, f"cylinder {c}", 12)
            + '"'
        )
    return s + f' & "{label(180, 242, "Flames exaggerate the change of peak pressure", 11)}</g></svg>"'


def repair_queue():
    """Every repair of the fleet at its place in the queue. The score puts the most suspicious truck on the left."""
    css = ".w{animation:walk 4s ease-in-out infinite alternate}@keyframes walk{from{transform:translateX(0)}}"
    x = "(6 + trucks[place] * 1200 / 5045)"

    def dots(test):
        return f'CONCATENATEX(FILTER(trucks, trucks[repair] = 1 && trucks[place] {test} cut), "M" & FORMAT({x}, "0") & " " & (120 - trucks[lane] * 13) & "h.1", "")'

    return (
        "VAR pick = TOPN(ROUND(COUNTROWS(trucks) * SELECTEDVALUE(check[check_pct], 5) / 100, 0), trucks, trucks[score], DESC, trucks[place], ASC) "
        'VAR cut = MAXX(pick, trucks[place]) VAR edge = FORMAT(6 + cut * 1200 / 5045, "0") RETURN '
        + HEAD.format(1232, 168)
        + moving(css)
        + f"<rect x='0' y='24' width='\" & edge & \"' height='106' fill='{CYAN}' opacity='.16'/><path d='M0 130H1212' stroke='{GREY}'/>"
        + f"<g class='w' style='transform:translateX(\" & edge & \"px)'><path d='M0 18V134' stroke='{CYAN}' stroke-width='3'/><path d='M0 12l8 8h-16z' fill='{CYAN}'/></g>"
        + f"<g stroke-linecap='round' stroke-width='11'><path stroke='{AMBER}' d='\" & {dots('<=')} & \"'/><path stroke='{RED}' opacity='.6' d='\" & {dots('>')} & \"'/></g>"
        + label(0, 150, "Front of the queue: highest score", 13, INK, "start")
        + label(1212, 150, "Back of the queue", 13, INK, "end")
        + label(
            606,
            150,
            "Each dot is one truck that needed the repair. Amber: found by checking up to the blue line. Red: missed.",
            13,
        )
        + '</g></svg>"'
    )


SWEEP = (
    moving(".r{transform-origin:200px 200px;animation:r 9s linear infinite}@keyframes r{to{transform:rotate(360deg)}}")
    + f"<path class='r' d='M200 200L200 8A192 192 0 0 1 265 19Z' fill='{INK}' opacity='.16'/>"
)
MEASURES = {
    "detection": {"Broken engine": (break_it(), ""), "Alarm lights": (alarms(), "")},
    "inventory": {"Cables": (cables(), ""), "Items": ("COUNTROWS(inventory)", "0")},
    "puzzles": {
        "Trip picture": (trip_picture(), ""),
        "Verdict": (verdict(), ""),
        "Score": (
            'VAR a = CALCULATE(SUM(puzzles[right]), ALL(puzzles)) VAR n = COUNTROWS(ALL(puzzles)) RETURN "NOxPrint is right in " & a & " of these " & n & " trips. I chose them so that it also fails."',
            "",
        ),
    },
    "injector": {"Three cylinders": (three_cylinders(), "")},
    "trucks": {"Repair queue": (repair_queue(), "")},
    "sql_steps": {"Cleaning": (cleaning(), "")},
    "questions": {
        "Query": (
            "VAR t = SELECTEDVALUE(questions[no], 11) RETURN "
            + HEAD.format(720, 500).replace("Segoe UI", "Consolas")
            + '" & CALCULATE(MAX(questions[drawing]), ALL(questions), questions[no] = t) & "</g></svg>"',
            "",
        )
    },
}
IMAGES = {
    "Cleaning",
    "Query",
    "Broken engine",
    "Alarm lights",
    "Cables",
    "Trip picture",
    "Verdict",
    "Three cylinders",
    "Repair queue",
}


def switched_on(columns):
    """DAX text that says which filters of a page are on. columns: {'table.column': 'Name'}"""
    parts = []
    for name, words in columns.items():
        c = "{}[{}]".format(*name.split("."))
        parts.append(
            f'IF(ISFILTERED({c}), "{words}: " & IF(COUNTROWS(VALUES({c})) > 3, COUNTROWS(VALUES({c})) & " chosen", CONCATENATEX(VALUES({c}), {c}, ", ")) & ". ", "")'
        )
    return f'VAR s = {" & ".join(parts)} RETURN IF(s = "", "No filter is on. You see everything.", "Filters on. " & s)'
