"""Builds the SQL database, the query answers, the tables and the Power BI project. Run: python powerbi/build_kit.py --rebuild   Then open powerbi/NOxPrint dashboard.pbip or powerbi/NOxPrint.pbip and press Refresh."""

import json
import math
import re
import shutil
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import charts
import database
import live
import marine
import dashboard

HERE = Path(__file__).resolve().parent
EXP = HERE.parent / "experiments"
CACHE = HERE.parent / "data/cache"
PICTURES = HERE / "pictures"
LIMIT = json.loads((EXP / "peer_limit.json").read_text())["limit_95"]
PARTS = {
    "Catalyst": r"SCR Catalyst|Catalyst Conversion",
    "NOx sensor": r"NOx(?! Conversion)",
    "Urea system": r"Diesel Exhaust Fluid|Reductant|Urea|\bDEF\b",
    "Particle filter": r"Particulate Filter|\bDPF\b",
    "EGR": r"EGR|Exhaust Gas Recirculation",
    "Coolant": r"Coolant",
    "Fuel": r"Fuel(?! Economy)",
    "Electrical supply": r"Power Supply|Battery",
    "Data link": r"Lost Communication|Multiplex|J1939|Network Data",
}
ORDER = "engines families codes detection parts ship_years ship_trend bench bench_parts fleet hour_cost prevented engine_tests mtu loss sensor_hours injector new_engine trucks gain check losses outages puzzles guesses inventory sql_steps questions rules ship_gap ship_log months cylinders shares asks".split()
RECALL = "Recalled families, tested 2011 to 2015"
OTHER = "Other families, tested 2011 to 2015"
HEAD = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {} {}'>"
GLOW = "<filter id='g' filterUnits='userSpaceOnUse' x='-50%25' y='-50%25' width='200%25' height='200%25'><feGaussianBlur stdDeviation='{}' result='b'/><feMerge><feMergeNode in='b'/><feMergeNode in='SourceGraphic'/></feMerge></filter>"


def nox_print(paths, level, n=150):
    """One engine drawn from its recording. Once around the clock is the whole trip. A longer ray is more NOx per CO2 (log scale). Grey rays are cold driving, red rays are above the limit, the dashed ring is the limit."""
    d = max((pd.read_parquet(p, columns=["nox_gs", "co2_gs", "cold"]) for p in paths), key=len)
    k = np.arange(len(d)) * n // len(d)
    d = d.groupby(k).agg(nox=("nox_gs", "sum"), co2=("co2_gs", "sum"), cold=("cold", "mean"))

    def reach(v):
        return 62 + 128 * np.clip((np.log10(np.maximum(v, 1e-9)) + 1.7) / 3.2, 0, 1)  # 0.02 to 30 g/kg

    v = (1000 * d.nox / d.co2.where(d.co2 > 0)).to_numpy()
    w = {"%234a6472": "", "%2343d6e6": "", "%23ff5a3c": ""}
    for i, (x, cold) in enumerate(zip(v, d.cold)):
        if not x > 0:
            continue
        a = 2 * math.pi * i / n
        s, c, q = math.sin(a), -math.cos(a), reach(x)
        w["%234a6472" if cold > 0.5 else "%23ff5a3c" if x > LIMIT else "%2343d6e6"] += (
            f"M{200 + 60 * s:.0f} {200 + 60 * c:.0f}L{200 + q * s:.0f} {200 + q * c:.0f}"
        )
    return (
        HEAD.format(400, 400)
        + GLOW.format(3)
        + "<g filter='url(%23g)' stroke-width='3.6' stroke-linecap='round' fill='none'>"
        + "".join(f"<path stroke='{c}' d='{p}'/>" for c, p in w.items() if p)
        + "</g>"
        + f"<circle cx='200' cy='200' r='{reach(LIMIT):.0f}' fill='none' stroke='%23ffffff' stroke-width='1.4' stroke-dasharray='4 5' opacity='.8'/><text x='200' y='206' text-anchor='middle' font-family='Segoe UI' font-size='34' font-weight='600' fill='%23eaf2f6'>"
        + ("?" if level != level else f"{level:.2f}")
        + "</text><text x='200' y='228' text-anchor='middle' font-family='Segoe UI' font-size='14' fill='%239fb4c0'>g per kg</text></svg>"
    )


GROUPS = {
    "Recalled families, tested 2011 to 2015": 1,
    "Other families, tested 2011 to 2015": 2,
    "Training data, 2016 and 2018": 3,
    "Sealed test data, 2019 and 2021": 4,
}


def swarm(e):
    """A place across the page for every engine, so that its group looks like a plume and no two dots overlap much."""
    out = pd.Series(np.nan, e.index)
    for g, x in e.dropna(subset=["level"]).groupby("test_group"):
        done = []
        for i, v in np.log10(x.level.clip(0.02)).sort_values().items():
            o = next(
                o
                for k in range(400)
                for o in (k * 0.02, -k * 0.02)
                if all(((o - a) / 0.085) ** 2 + ((v - b) / 0.085) ** 2 >= 1 for a, b in done)
            )
            done.append((o, v))
            out[i] = round(GROUPS[g] + o, 3)
    return out


def extract():
    """Writes the raw tables: files as they came, and results of the experiments. All cleaning is in sql/1_clean.sql."""
    out = HERE / "raw"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()

    def read(name):
        return pd.read_csv(EXP / f"{name}.csv", dtype=str, keep_default_na=False)

    rows, kind = [], ""
    for line in (
        (EXP / "sealed_result.txt").read_text(encoding="utf8").split("A. frozen")[1].split("B. every")[0].split("\n")
    ):
        m = re.match(
            r"(healthy|less NOx removed|sensor drift|sensor stuck)?\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$",
            line,
        )
        if not m:
            continue
        kind = m[1] or kind
        size = float(m[2])
        name = {
            "healthy": "Nothing added",
            "less NOx removed": f"Catalyst loses {size:.0f} points",
            "sensor drift": f"Sensor drifts {size:.0f} ppm per hour",
            "sensor stuck": "Sensor stuck",
        }[kind]
        rows += [
            dict(fault=name, size=size, method=q, flagged_pct=v)
            for q, v in zip(("NOxPrint", "Own normal only", "Fixed limit"), m.groups()[2:])
        ]
    assert len(rows) == 21
    spots = json.loads((PICTURES / "spots.json").read_text())
    live_tables = live.tables()
    raw = dict(
        recordings=read("real_faults")[
            ["file", "set", "level", "status", "family", "nox_pass_ratio", "codes", "miles"]
        ].replace("nan", ""),
        recall=read("recall_result")[["file", "engine", "recalled"]],
        limits=pd.DataFrame([("peer limit, g NOx per kg CO2", LIMIT)], columns=["name", "value"]),
        code_words=pd.DataFrame([(k, v.replace(r"\b", r"\y")) for k, v in PARTS.items()], columns=["part", "pattern"]),
        detection=pd.DataFrame(rows),
        parts=pd.DataFrame([(k, *spots[k][:2]) for k in PARTS], columns=["part", "x", "y"]),
        trucks=read("fleet_scores"),
        sensor_hours=read("ship_sensor_hours")[["start", "engine_rpm", *(f"cyl_{i}_temp_c" for i in range(1, 7))]],
        new_engine=read("unseen_engine_result"),
        engine_tests=read("all_engines").drop(columns=["source", "proof"]),
        mtu=read("mtu_engines"),
        bench=read("marine_result"),
        injector=charts.injector(),
        outages=pd.DataFrame(
            [("Will not start", 89), ("Fails while taking load", 101), ("Fails after one hour", 115)],
            columns=["failure", "events"],
        ),
        **marine.raw(),
        puzzles=live_tables["puzzles"].drop(columns=["alarm_path", "drawing"]),
        guesses=live_tables["guesses"],
        inventory=live_tables["inventory"].drop(columns="drawing"),
        rules=dashboard.rules(),
    )

    def save(n, t):
        return t.to_csv(out / f"{n}.csv", index=False, lineterminator="\n")

    for n, t in raw.items():
        save(n, t)
    return save, live_tables


def draw(c, live_tables):
    """Pictures of the cleaned data, drawn in Python and joined to the views by their key."""

    def ask(q):
        return pd.DataFrame((c.execute(q), c.fetchall())[1], columns=[d.name for d in c.description])

    e = ask('SELECT engine, test_group, level::float FROM clean.engines ORDER BY engine COLLATE "C"')
    files = ask("SELECT engine, file FROM clean.recordings ORDER BY line").groupby("engine").file.agg(list)
    prints = [nox_print([next(CACHE.glob(f"*/{f}")) for f in files[n]], v) for n, v in zip(e.engine, e.level)]
    gap = ask(
        "SELECT year, no, percentile_cont(0.5) WITHIN GROUP (ORDER BY gap_c) AS gap FROM clean.ship_gaps GROUP BY year, no"
    )
    pictures = marine.drawings(gap.pivot(index="year", columns="no", values="gap"))
    pictures["engine"] = pd.DataFrame(dict(key=e.engine, svg=prints))
    trips = live_tables["puzzles"]
    pictures["trip"] = pd.DataFrame(dict(key=trips.trip, svg=trips.drawing))
    pictures["trip alarm"] = pd.DataFrame(dict(key=trips.trip, svg=trips.alarm_path))
    pictures["inventory"] = live_tables["inventory"][["item", "drawing"]].set_axis(["key", "svg"], axis=1)
    return (
        pd.concat([t.assign(kind=k) for k, t in pictures.items()])[["kind", "key", "svg"]],
        pd.DataFrame(dict(engine=e.engine, x=swarm(e))),
    )


def fill():
    """Raw files, clean tables, pictures, views. Returns what each view gives to Power BI."""
    save, live_tables = extract()
    con = database.connect()
    with con, con.cursor() as c:
        database.clean(c)
        for name, t in zip(("drawings", "plume"), draw(c, live_tables)):
            save(name, t)
            database.load_raw(c, HERE / "raw" / f"{name}.csv")
        answers = database.report(c)
        tabs = {}
        for n in ORDER:
            c.execute(f'SELECT * FROM report."{n}"')
            tabs[n] = pd.DataFrame(c.fetchall(), columns=[d.name for d in c.description])
    con.close()
    e = tabs["engines"]
    assert e.level.count() == 250 and tabs["families"].engines.sum() == len(e)
    for n in ("ship_log", "months"):
        tabs[n].month = pd.to_datetime(tabs[n].month)
    return tabs, answers


# ---- Power BI model (TMDL) ----
TYPE = {
    "O": ("string", "type text"),
    "i": ("int64", "Int64.Type"),
    "f": ("double", "type number"),
    "M": ("dateTime", "type date"),
}
MEASURES = {
    "engines": {
        "Engines": ("COUNTROWS(engines)", "#,0"),
        "Engines above limit": ("CALCULATE(COUNTROWS(engines), engines[above_limit] = 1) + 0", "#,0"),
        "Above limit %": ("DIVIDE([Engines above limit], COUNT(engines[level]))", "0%"),
        "Middle NOx level": ("MEDIAN(engines[level])", "0.00"),
        "NOx level": ("AVERAGE(engines[level])", "0.00"),
        "Miles driven": ("AVERAGE(engines[miles])", "#,0"),
        "Failed official test %": (
            "DIVIDE(CALCULATE(COUNTROWS(engines), FILTER(engines, NOT ISBLANK(engines[nox_pass_ratio]) && engines[nox_pass_ratio] < 0.9)), COUNT(engines[nox_pass_ratio]))",
            "0%",
        ),
    },
    "codes": {"Engines with a code": ("DISTINCTCOUNT(codes[engine])", "#,0")},
    "detection": {"Checks flagged": ("DIVIDE(AVERAGE(detection[flagged_pct]), 100)", "0%"), "Lamp wall": ("LAMPS", "")},
    "parts": {"Across": ("MAX(parts[x])", "0.00"), "Up": ("MAX(parts[y])", "0.00")},
}
PICKED = 'VAR e = IF(COUNTROWS(VALUES(engines[engine])) = 1, VALUES(engines[engine]), "2014_BCEXH0912XAQ_170") RETURN '
MEASURES["engines"] |= {
    "Plume place": ("MAX(engines[plume])", "0.00"),
    "Plume height": ("MAX(engines[height])", "0.00"),
    "Recalled above limit": (f'CALCULATE([Above limit %], engines[test_group] = "{RECALL}")', "0%"),
    "Others above limit": (f'CALCULATE([Above limit %], engines[test_group] = "{OTHER}")', "0%"),
    "Big print": (PICKED + "CALCULATE(MAX(engines[nox_print]), engines[engine] = e)", ""),
    "Story": (
        PICKED
        + """VAR m = CALCULATE(MAX(engines[miles]), engines[engine] = e) VAR p = CALCULATE(MIN(engines[nox_pass_ratio]), engines[engine] = e) VAR v = CALCULATE(MAX(engines[level]), engines[engine] = e) VAR c = CALCULATE(CONCATENATEX(VALUES(codes[part]), LOWER(codes[part]), ", "), engines[engine] = e) RETURN e & UNICHAR(10) & UNICHAR(10) & IF(ISBLANK(m), "Mileage not known", FORMAT(m, "#,0") & " miles") & UNICHAR(10) & IF(ISBLANK(v), "NOx level could not be measured", IF(v > LIMIT, "Above the limit for similar engines", "Under the limit for similar engines")) & UNICHAR(10) & IF(ISBLANK(p), "No official result", IF(p < 0.9, "Failed the official NOx test", "Passed the official NOx test")) & UNICHAR(10) & IF(c = "", "No stored fault code for a listed part", "Stored fault codes for: " & c)""".replace(
            "v > LIMIT", f"v > {LIMIT}"
        ),
        "",
    ),
}


def lamps():
    """DAX that draws 100 lamps for each method as one SVG picture. A lit lamp is one flagged check in 100."""

    def dots(cond, x0):
        return f"""CONCATENATEX(FILTER(GENERATESERIES(0, 99), [Value] {cond}), "M" & ({x0} + MOD([Value], 10) * 32) & " " & (110 + INT([Value] / 10) * 32) & "h.1", "")"""

    body = []
    for x0, name, c in (
        (46, "NOxPrint", "%23ff5a3c"),
        (446, "Own normal only", "%23ffb454"),
        (846, "Fixed limit", "%2343d6e6"),
    ):
        v = "p" + str(x0)
        body.append(
            (
                f'VAR {v} = CALCULATE(AVERAGE(detection[flagged_pct]), detection[method] = "{name}", detection[fault] = f) ',
                f"""& "<text x='{x0 - 13}' y='52' font-size='44' font-weight='600' fill='{c}'>" & FORMAT({v}, "0") & "</text><text x='{x0 + 70}' y='52' font-size='22' fill='%23eaf2f6'>{name}</text><path d='" & {dots(f">= {v}", x0)} & "' stroke='%23223642' stroke-width='24'/><path filter='url(%23g)' d='" & {dots(f"< {v}", x0)} & "' stroke='{c}' stroke-width='24'/>" """,
            )
        )
    return (
        'VAR f = SELECTEDVALUE(detection[fault], "Catalyst loses 5 points") '
        + "".join(a for a, _ in body)
        + f"RETURN \"{HEAD.format(1180, 440)}{GLOW.format(5)}<g font-family='Segoe UI' stroke-linecap='round' fill='none'>\" ".replace(
            "'", "'"
        )
        + "".join(b for _, b in body)
        + "& \"<text x='33' y='436' font-size='16' fill='%239fb4c0'>Fault shown: \" & f & \"</text></g></svg>\""
    )


MEASURES["detection"]["Lamp wall"] = (lamps(), "")
MEASURES["engines"]["Big print"] = (
    PICKED + f'SUBSTITUTE(CALCULATE(MAX(engines[nox_print]), engines[engine] = e), "</svg>", "{live.SWEEP}</svg>")',
    "",
)
for more in (marine.MEASURES, charts.MEASURES, live.MEASURES, dashboard.MEASURES):
    for table, measures in more.items():
        MEASURES[table] = MEASURES.get(table, {}) | measures
IMAGES = marine.IMAGES | live.IMAGES | dashboard.IMAGES | {"Big print", "Lamp wall"}


def page_filters(items):
    """{'table.column': name} of the filters that a page shows as buttons."""
    out = {}
    for v in items:
        if v["visual"]["visualType"] == "slicer":
            c = v["visual"]["query"]["queryState"]["Values"]["projections"][0]["queryRef"]
            alt = v["visual"]["visualContainerObjects"]["general"][0]["properties"]["altText"]["expr"]["Literal"]
            out[c] = alt["Value"].strip("'").replace("''", "'").split(" (")[0].split(", %")[0]
    return out


def model(tabs, root):
    for title, _, items in pages():  # one text for each page that says which filters are on
        on = page_filters(items)
        MEASURES.setdefault(next(iter(on)).split(".")[0], {})[f"Filters on {title}"] = (live.switched_on(on), "")
    d = root / "definition"
    (d / "tables").mkdir(parents=True)
    (root / "definition.pbism").write_text(json.dumps({"version": "4.0", "settings": {}}))
    (d / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1600\n")
    (d / "model.tmdl").write_text(
        "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n\n"
        + "".join(f"ref table {n}\n" for n in tabs)
    )
    # Source: "Database" reads the PostgreSQL views, "Files" the same tables as files, for a computer without the database.
    ask = 'IsParameterQuery=true, {}Type="Text", IsParameterQueryRequired=true'
    (d / "expressions.tmdl").write_text(
        "\n".join(
            f'expression {n} = "{v}" meta [{ask.format(more)}]\n\n\tannotation PBI_ResultType = Text\n'
            for n, v, more in (
                ("Source", "Files", 'List={"Database", "Files"}, DefaultValue="Files", '),
                ("Server", "localhost:5432", ""),
                ("Folder", f"{HERE / 'data'}\\", ""),
            )
        )
    )
    (d / "relationships.tmdl").write_text(
        "relationship engine_family\n\tfromColumn: engines.family\n\ttoColumn: families.family\n\nrelationship code_engine\n\tcrossFilteringBehavior: bothDirections\n\tfromColumn: codes.engine\n\ttoColumn: engines.engine\n\nrelationship code_part\n\tfromColumn: codes.part\n\ttoColumn: parts.part\n\nrelationship log_month\n\tfromColumn: ship_log.month\n\ttoColumn: months.month\n\nrelationship log_cylinder\n\tfromColumn: ship_log.no\n\ttoColumn: cylinders.no\n"
    )
    for n, t in tabs.items():
        s = f"table {n}\n\n"
        for k, (dax, fmt) in MEASURES.get(n, {}).items():
            s += (
                f"\tmeasure '{k}' = {dax}\n"
                + (f"\t\tformatString: {fmt}\n" if fmt else "")
                + ("\t\tdataCategory: ImageUrl\n" if k in IMAGES else "")
                + "\n"
            )
        for c in t:
            s += (
                f"\tcolumn {c}\n\t\tdataType: {TYPE[t[c].dtype.kind][0]}\n\t\tsummarizeBy: none\n\t\tsourceColumn: {c}\n"
                + (
                    "\t\tsortByColumn: sign_order\n"
                    if c == "sign"
                    else "\t\tsortByColumn: speed_no\n"
                    if c == "speed" and n == "ship_log"
                    else "\t\tsortByColumn: place\n"
                    if c == "pick"
                    else "\t\tformatString: 0\n"
                    if c == "size"
                    else "\t\tsortByColumn: problem_no\n"
                    if c == "problem"
                    else "\t\tsortByColumn: level_no\n"
                    if c == "nox_level"
                    else "\t\tsortByColumn: service_no\n"
                    if c == "service"
                    else "\t\tformatString: mmm yyyy\n"
                    if c == "month" and n in ("ship_log", "months")
                    else ""
                )
                + (
                    "\t\tdataCategory: ImageUrl\n"
                    if c == "nox_print"
                    else "\t\tisHidden\n"
                    if c
                    in (
                        "plume",
                        "height",
                        "x",
                        "y",
                        "drawing",
                        "strip",
                        "alarm_path",
                        "lane",
                        "truth",
                        "said",
                        "right",
                    )
                    else ""
                )
                + "\n"
            )
        types = ", ".join(f'{{"{c}", {TYPE[t[c].dtype.kind][1]}}}' for c in t)
        s += f'\tpartition {n} = m\n\t\tmode: import\n\t\tsource =\n\t\t\t\tlet\n\t\t\t\t\tRows = if Source = "Database" then PostgreSQL.Database(Server, "{database.NAME}"){{[Schema="report", Item="{n}"]}}[Data] else Table.PromoteHeaders(Csv.Document(File.Contents(Folder & "{n}.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]), [PromoteAllScalars=true]),\n\t\t\t\t\tTyped = Table.TransformColumnTypes(Rows, {{{types}}}, "en-US")\n\t\t\t\tin\n\t\t\t\t\tTyped\n'
        (d / "tables" / f"{n}.tmdl").write_text(s, encoding="utf8")


# ---- Power BI report (PBIR) ----
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
INK, RED, CYAN, AMBER, GREY, GROUND, PANEL = "#EAF2F6", "#FF5A3C", "#43D6E6", "#FFB454", "#9FB4C0", "#03070B", "#0B161E"


def lit(v):
    return {
        "expr": {
            "Literal": {
                "Value": v if isinstance(v, str) else ("true" if v else "false") if isinstance(v, bool) else f"{v}D"
            }
        }
    }


def text(v):
    return lit("'" + v.replace("'", "''") + "'")


def colour(v):
    return {"solid": {"color": text(v)}}


def field(name):
    """'engines.family' is a column, 'engines.[Engines]' is a measure."""
    t, c = name.split(".", 1)
    m = c.startswith("[")
    c = c.strip("[]")
    return {
        "field": {"Measure" if m else "Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}},
        "queryRef": f"{t}.{c}",
        "nativeQueryRef": c,
    }


def visual(kind, box, title="", roles=None, objects=None, sort=None, names=None, alt="", clear=False):
    v = {"visualType": kind, "drillFilterOtherVisuals": True}
    if roles:
        v["query"] = {
            "queryState": {
                r: {
                    "projections": [
                        dict(field(f), **({"displayName": names[f]} if names and f in names else {})) for f in fs
                    ]
                }
                for r, fs in roles.items()
            }
        }
        if sort:
            v["query"]["sortDefinition"] = {
                "sort": [{"field": field(sort[0])["field"], "direction": sort[1]}],
                "isDefaultSort": False,
            }
    if objects:
        v["objects"] = objects
    box_style = {
        "title": [
            {
                "properties": {
                    "show": lit(bool(title)),
                    **(
                        {
                            "text": text(title),
                            "fontSize": lit(12),
                            "bold": lit(True),
                            "fontColor": colour(INK),
                            "titleWrap": lit(True),
                        }
                        if title
                        else {}
                    ),
                }
            }
        ],
        "general": [{"properties": {"altText": text(alt or title)}}],
    }
    if clear or kind in ("textbox", "image", "pageNavigator"):
        box_style["background"] = [{"properties": {"show": lit(False)}}]
    v["visualContainerObjects"] = box_style
    x, y, w, h = box
    return {"position": {"x": x, "y": y, "z": 0, "width": w, "height": h, "tabOrder": 0}, "visual": v}


def words(box, *lines):
    return visual(
        "textbox",
        box,
        objects={
            "general": [
                {
                    "properties": {
                        "paragraphs": [
                            {
                                "textRuns": [
                                    {
                                        "value": v,
                                        "textStyle": {
                                            "fontSize": f"{s}pt",
                                            "color": c,
                                            **({"fontWeight": "bold"} if b else {}),
                                        },
                                    }
                                ]
                            }
                            for v, s, c, b in lines
                        ]
                    }
                }
            ]
        },
        alt=lines[0][0],
    )


def point(table_col, value, c):
    f = field(table_col)["field"]
    return {
        "properties": {"fill": colour(c)},
        "selector": {
            "data": [
                {
                    "scopeId": {
                        "Comparison": {"ComparisonKind": 0, "Left": f, "Right": {"Literal": {"Value": f"'{value}'"}}}
                    }
                }
            ]
        },
    }


def off(*names):
    return {n: [{"properties": {"show": lit(False)}}] for n in names}


def number(box, measure, c, size=54):
    return visual(
        "card",
        box,
        "",
        {"Values": [measure]},
        {
            "labels": [{"properties": {"fontSize": lit(size), "color": colour(c), "labelDisplayUnits": lit(1)}}],
            **off("categoryLabels"),
        },
        alt=measure,
        clear=True,
    )


def picture(box, measure, alt):
    return visual(
        "image",
        box,
        objects={
            "image": [
                {"properties": {"sourceType": text("imageData"), "sourceField": {"expr": field(measure)["field"]}}}
            ],
            "imageScaling": [{"properties": {"imageScalingType": text("Fit")}}],
        },
        alt=alt,
    )


HIDE = [{"properties": {"show": lit(False), "gridlineShow": lit(False), "showAxisTitle": lit(False)}}]


SIX = [
    "#338ced",
    "#e76624",
    "#00a888",
    "#d28e05",
    "#e24d8b",
    "#0aac23",
]  # checked for colour-blind readers on this background


def grid(image=0, pad=4, size=11):
    cell = {
        "fontColorPrimary": colour(INK),
        "fontColorSecondary": colour(INK),
        "backColorPrimary": colour(PANEL),
        "backColorSecondary": colour(PANEL),
    }
    return {
        "values": [{"properties": cell}],
        "columnHeaders": [{"properties": {"fontColor": colour(GREY), "backColor": colour(PANEL)}}],
        "total": [{"properties": {"totals": lit(False)}}],
        "grid": [
            {
                "properties": {
                    "gridVertical": lit(False),
                    "gridHorizontalColor": colour("#1C2E39"),
                    "outlineColor": colour("#1C2E39"),
                    "rowPadding": lit(pad),
                    "textSize": lit(size),
                    **({"imageHeight": lit(image)} if image else {}),
                }
            }
        ],
    }


def pages():
    """Name, background picture, visuals. Every page is 1280 by 720."""

    def choose(box, column, alt):
        return visual(
            "slicer",
            box,
            "",
            {"Values": [column]},
            {
                "data": [{"properties": {"mode": text("Basic")}}],
                "general": [{"properties": {"orientation": lit("1D")}}],
                "selection": [{"properties": {"singleSelect": lit(True)}}],
                **off("header"),
                "items": [
                    {"properties": {"fontColor": colour(INK), "background": colour("#16252F"), "textSize": lit(11)}}
                ],
            },
            alt=alt,
            clear=True,
        )

    whole = (0, 0, 1280, 720)
    BLUE, ORANGE, AQUA, YELLOW, PINK, GREEN = SIX

    def lines(t):
        return {"dataPoint": [point(f"{t}.cylinder", f"Cylinder {i + 1}", c) for i, c in enumerate(SIX)]}

    KINDS = [("Normal", GREY), ("Other fault", BLUE), ("One hole blocked", AMBER), ("Two holes blocked", RED)]
    kinds = {"dataPoint": [point("injector.kind", k, c) for k, c in KINDS]}

    def methods(t):
        return {
            "dataPoint": [
                point(f"{t}.method", k, c)
                for k, c in (("NOxPrint", RED), ("Own normal only", AMBER), ("Fixed limit", CYAN))
            ]
        }

    def one(c):
        return {"dataPoint": [{"properties": {"fill": colour(c)}}], **off("legend")}

    def pick(x, y, w, column, name, kind="Basic"):
        """A filter with its name above it. Ctrl + click takes more than one."""
        return [
            words((x - 6, y, w, 30), (name, 10, GREY, False)),
            visual(
                "slicer",
                (x, y + 24, w, 40),
                "",
                {"Values": [column]},
                {
                    "data": [{"properties": {"mode": text(kind)}}],
                    "general": [{"properties": {"orientation": lit("1D")}}] if kind == "Basic" else [],
                    "selection": [{"properties": {"singleSelect": lit(False), "strictSingleSelect": lit(False)}}],
                    **off("header"),
                    "items": [
                        {"properties": {"fontColor": colour(INK), "background": colour("#16252F"), "textSize": lit(10)}}
                    ],
                },
                alt=name,
                clear=True,
            ),
        ]

    def chart(kind, box, title, x, y, series=None, look=None, sort=None, names=None, labels=False, low=None, high=None):
        axis = {"showAxisTitle": lit(False), "labelColor": colour(GREY), "fontSize": lit(9)}
        small = {"gridlineShow": lit(True), "gridlineColor": colour("#1C2E39")}
        roles = {"Category": [x], "Y": y if isinstance(y, list) else [y], **({"Series": [series]} if series else {})}
        return visual(
            kind,
            box,
            title,
            roles,
            {
                "categoryAxis": [{"properties": {**axis, "gridlineShow": lit(False), "maxMarginFactor": lit(45)}}],
                "valueAxis": [
                    {
                        "properties": {
                            **axis,
                            **small,
                            **({"start": lit(low)} if low is not None else {}),
                            **({"end": lit(high)} if high is not None else {}),
                        }
                    }
                ],
                "legend": [
                    {
                        "properties": {
                            "show": lit(True),
                            "position": text("Top"),
                            "labelColor": colour(INK),
                            "fontSize": lit(9),
                            "showTitle": lit(False),
                        }
                    }
                ],
                "labels": [{"properties": {"show": lit(labels), "color": colour(INK), "fontSize": lit(9)}}],
                **(
                    {"lineStyles": [{"properties": {"strokeWidth": lit(2), "showMarker": lit(False)}}]}
                    if kind == "lineChart"
                    else {}
                ),
                **(look or {}),
            },
            sort or (x, "Ascending"),
            names,
        )

    def heat(box, title, row, column, measure, back, front):
        t = measure.split(".")[0]

        def by(m):
            return {"solid": {"color": {"expr": field(f"{t}.[{m}]")["field"]}}}

        return visual(
            "pivotTable",
            box,
            title,
            {"Rows": [row], "Columns": [column], "Values": [measure]},
            {
                **grid(0, 2, 10),
                "rowHeaders": [{"properties": {"fontColor": colour(INK), "backColor": colour(PANEL)}}],
                "subTotals": [{"properties": {"rowSubtotals": lit(False), "columnSubtotals": lit(False)}}],
                "columnHeaders": [
                    {
                        "properties": {
                            "fontColor": colour(GREY),
                            "backColor": colour(PANEL),
                            "wordWrap": lit(True),
                            "autoSizeColumnWidth": lit(True),
                        }
                    }
                ],
                "values": [
                    {
                        "properties": {
                            "fontColorPrimary": colour(INK),
                            "fontColorSecondary": colour(INK),
                            "backColorPrimary": colour(PANEL),
                            "backColorSecondary": colour(PANEL),
                        }
                    }
                ]
                + (
                    [
                        {
                            "properties": {"backColor": by(back), "fontColor": by(front)},
                            "selector": {
                                "data": [{"dataViewWildcard": {"matchingOption": 1}}],
                                "metadata": measure.replace("[", "").replace("]", ""),
                            },
                        }
                    ]
                    if back
                    else []
                ),
            },
            names={row: row.split(".")[1].capitalize(), column: column.split(".")[1].capitalize()},
        )

    def alone(v):
        """The filters of the page do not change this chart."""
        return {**v, "alone": True}

    def upright(box, column, alt, one_only=True):
        return visual(
            "slicer",
            box,
            "",
            {"Values": [column]},
            {
                "data": [{"properties": {"mode": text("Basic")}}],
                "general": [{"properties": {"orientation": lit("0D")}}],
                "selection": [{"properties": {"singleSelect": lit(one_only), "strictSingleSelect": lit(False)}}],
                **off("header"),
                "items": [
                    {"properties": {"fontColor": colour(INK), "background": colour("#16252F"), "textSize": lit(12)}}
                ],
            },
            alt=alt,
            clear=True,
        )

    yield (
        "Break it",
        "xray.png",
        [
            picture(whole, "detection.[Broken engine]", "The engine with the chosen fault. Moving dots are NOx"),
            words(
                (700, 12, 560, 100),
                ("Break this engine", 30, INK, True),
                ("Choose what goes wrong. Then see who would notice.", 14, GREY, False),
            ),
            upright((706, 104, 300, 250), "detection.fault", "Fault"),
            words(
                (1016, 104, 250, 250),
                ("What you see", 12, INK, True),
                (
                    "Amber is NOx, blue is cleaned gas. A healthy catalyst removes 95% here. A weaker one lets more amber through. A broken sensor changes only the small screen, so the engine looks guilty but is not.",
                    11,
                    GREY,
                    False,
                ),
            ),
            words((700, 354, 560, 42), ("Out of 100 checks, how many raise the alarm?", 14, INK, True)),
            picture((706, 396, 550, 212), "detection.[Alarm lights]", "Share of checks flagged by three methods"),
            words(
                (700, 610, 560, 54),
                (
                    "Real results on 61 truck engines that the model had never seen. The faults are simulated, the drawing is an illustration.",
                    9,
                    GREY,
                    False,
                ),
            ),
        ],
    )
    states = {
        "dataPoint": [
            point("inventory.status", k, c)
            for k, c in (("Used", CYAN), ("Tried, then dropped", AMBER), ("Not used", RED))
        ]
    }
    yield (
        "Used or not",
        "",
        [
            words(
                (28, 8, 1220, 80),
                ("What is plugged in, and what is not", 26, INK, True),
                (
                    "Blue cables carry something into NOxPrint. Amber was tried and then unplugged. Red was never connected. The small text gives the reason.",
                    12,
                    GREY,
                    False,
                ),
            ),
            *pick(24, 88, 420, "inventory.kind", "What to look at (Data if you choose none)"),
            *pick(470, 88, 440, "inventory.status", "State"),
            picture((24, 162, 890, 498), "inventory.[Cables]", "Each item with its cable and the reason"),
            alone(
                chart(
                    "barChart",
                    (930, 88, 326, 250),
                    "All items. Click a bar to filter.",
                    "inventory.kind",
                    "inventory.[Items]",
                    "inventory.status",
                    states,
                    labels=True,
                )
            ),
            visual(
                "donutChart",
                (930, 346, 326, 314),
                "The chosen items by state",
                {"Category": ["inventory.status"], "Y": ["inventory.[Items]"]},
                {
                    **states,
                    **off("legend"),
                    "labels": [{"properties": {"show": lit(True), "color": colour(INK), "fontSize": lit(10)}}],
                },
            ),
        ],
    )
    yield (
        "SQL",
        "",
        [
            words(
                (28, 8, 1220, 80),
                ("The SQL behind the numbers", 26, INK, True),
                (
                    "PostgreSQL cleans the raw tables and feeds every page of this report. Left: what the cleaning changed, and why. Right: choose a question, read its SQL and the answer.",
                    12,
                    GREY,
                    False,
                ),
            ),
            picture((24, 92, 500, 570), "sql_steps.[Cleaning]", "Rows before and after each cleaning step"),
            *pick(536, 88, 720, "questions.question", "Question (number 11 if you choose none)", "Dropdown"),
            picture((536, 162, 720, 500), "questions.[Query]", "The SQL of the chosen question and its answer"),
        ],
    )
    yield (
        "Guess",
        "",
        [
            words(
                (28, 8, 1220, 80),
                ("You against NOxPrint: what happened to this engine?", 26, INK, True),
                (
                    "Choose a trip, look at its second half, then answer. Clear the filters to play again.",
                    12,
                    GREY,
                    False,
                ),
            ),
            *pick(24, 88, 420, "puzzles.trip", "Trip"),
            picture((24, 160, 800, 440), "puzzles.[Trip picture]", "One recorded trip in two halves"),
            words((836, 88, 420, 34), ("Your answer", 12, INK, True)),
            upright((842, 116, 414, 150), "guesses.guess", "Your answer"),
            picture((842, 276, 414, 290), "puzzles.[Verdict]", "Your answer and NOxPrint's answer against the truth"),
            visual(
                "card",
                (842, 590, 414, 60),
                "",
                {"Values": ["puzzles.[Score]"]},
                {
                    "labels": [{"properties": {"fontSize": lit(11), "color": colour(GREY)}}],
                    "wordWrap": [{"properties": {"show": lit(True)}}],
                    **off("categoryLabels"),
                },
                alt="NOxPrint's result on these trips",
                clear=True,
            ),
            words(
                (24, 606, 800, 56),
                ("Hints", 11, INK, True),
                (
                    "A weak catalyst jumps up and stays up. A drifting sensor climbs slowly. A stuck sensor repeats itself all the time.",
                    11,
                    GREY,
                    False,
                ),
            ),
        ],
    )
    yield (
        "Ship engine",
        "ship_xray.png",
        [
            picture(
                whole,
                "ship_years.[Cylinder picture]",
                "The six cylinders of the chosen year, with the temperature gap of each to the other five",
            ),
            visual(
                "lineChart",
                (24, 500, 900, 162),
                "Gap to the other five cylinders, °C. Each point is 100 hourly rounds, in time order.",
                {
                    "Category": ["ship_trend.step"],
                    "Y": ["ship_trend.[Gap to the others]"],
                    "Series": ["ship_trend.cylinder"],
                },
                {
                    **lines("ship_trend"),
                    "legend": [
                        {
                            "properties": {
                                "show": lit(True),
                                "position": text("Top"),
                                "labelColor": colour(INK),
                                "fontSize": lit(8),
                                "showTitle": lit(False),
                            }
                        }
                    ],
                    "categoryAxis": [
                        {"properties": {"show": lit(False), "showAxisTitle": lit(False), "gridlineShow": lit(False)}}
                    ],
                    "valueAxis": [
                        {
                            "properties": {
                                "showAxisTitle": lit(False),
                                "gridlineColor": colour("#1C2E39"),
                                "labelColor": colour(GREY),
                            }
                        }
                    ],
                },
                ("ship_trend.step", "Ascending"),
                alt="Temperature gap of each cylinder over time",
                clear=True,
            ),
            words(
                (846, 12, 420, 180),
                ("Cylinder 4 warmed up, cylinder 6 cooled down", 20, INK, True),
                (
                    "Navy training ship Gloria. Each number is how much hotter or cooler a cylinder runs than the other five, in °C. Red moved 10 °C or more since the year before.",
                    12,
                    GREY,
                    False,
                ),
            ),
            choose((846, 186, 400, 46), "ship_years.year", "Choose a year"),
            *pick(940, 468, 316, "ship_trend.no", "Cylinders in the chart"),
            words(
                (934, 536, 330, 130),
                ("What this does not say", 12, INK, True),
                (
                    "A change can be wear, a repair or a new sensor. No repair records exist, so this is a reason to look, not a fault. At most 0.1% of rounds passed the Navy's 390 °C limit. The engine is an illustration.",
                    10,
                    GREY,
                    False,
                ),
            ),
        ],
    )
    yield (
        "Ship sensors",
        "",
        [
            words(
                (28, 8, 1220, 80),
                ("1,072 running hours from the ship's own sensors", 24, INK, True),
                (
                    "Gloria's main engine, September to December 2025. A cylinder is compared with the other five, then with its own usual gap in September. Red is hotter, blue is cooler.",
                    12,
                    GREY,
                    False,
                ),
            ),
            *pick(24, 88, 400, "sensor_hours.month", "Month"),
            *pick(440, 88, 400, "sensor_hours.speed", "Engine speed"),
            *pick(856, 88, 400, "sensor_hours.no", "Cylinder"),
            heat(
                (24, 162, 860, 246),
                "Change from the usual gap, °C, by week",
                "sensor_hours.cylinder",
                "sensor_hours.week",
                "sensor_hours.[Change from usual]",
                "Heat colour",
                "Heat text",
            ),
            chart(
                "clusteredBarChart",
                (896, 162, 360, 246),
                "Mean change in the chosen hours, °C",
                "sensor_hours.cylinder",
                "sensor_hours.[Change from usual]",
                look={
                    "dataPoint": [
                        {
                            "properties": {
                                "fill": {"solid": {"color": {"expr": field("sensor_hours.[Heat colour]")["field"]}}}
                            },
                            "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]},
                        }
                    ],
                    **off("legend"),
                },
                labels=True,
            ),
            chart(
                "lineChart",
                (24, 416, 616, 246),
                "Exhaust temperature, °C. Days since 8 September 2025.",
                "sensor_hours.day_no",
                "sensor_hours.[Temperature]",
                "sensor_hours.cylinder",
                {**lines("sensor_hours"), **off("legend")},
                low=100,
            ),
            chart(
                "lineChart",
                (648, 416, 608, 246),
                "Exhaust temperature by engine speed (rpm), °C",
                "sensor_hours.speed_20",
                "sensor_hours.[Temperature]",
                "sensor_hours.cylinder",
                {
                    **lines("sensor_hours"),
                    "legend": [
                        {
                            "properties": {
                                "show": lit(True),
                                "position": text("Right"),
                                "labelColor": colour(INK),
                                "fontSize": lit(9),
                                "showTitle": lit(False),
                            }
                        }
                    ],
                },
                low=100,
            ),
        ],
    )
    yield (
        "Real faults",
        "ship_parts.png",
        [
            picture(
                whole,
                "bench_parts.[Part picture]",
                "The four damaged parts, with how often the fault was found and named",
            ),
            words(
                (690, 8, 580, 130),
                ("Real faults: 10 of 13 found", 22, INK, True),
                (
                    "Engineers damaged a marine test engine. Red is above the alarm limit. 2 of 13 normal parts also raised an alarm. The fault was named in only 6 of 13. A second method, made after seeing these runs, names all 13.",
                    12,
                    GREY,
                    False,
                ),
            ),
            choose((690, 146, 566, 44), "bench.fault", "Choose a fault"),
            *pick(826, 188, 430, "bench.load", "Engine load"),
            picture((840, 258, 416, 404), "bench.[Strips]", "Thirteen test runs with the time to the alarm"),
        ],
    )
    yield (
        "Injector",
        "",
        [
            words(
                (28, 8, 1220, 80),
                ("A blocked injector shows as one weak cylinder", 24, INK, True),
                (
                    "Two real runs, opened once after the rules were locked. 9 of 9 load steps alarmed, all on cylinder 3, and none of the 26 other parts. The authors had already named cylinder 3.",
                    12,
                    GREY,
                    False,
                ),
            ),
            *pick(24, 88, 560, "injector.kind", "State of the engine"),
            *pick(600, 88, 330, "injector.load", "Load"),
            *pick(946, 88, 310, "injector.cylinder", "Cylinder (3 if you choose none)"),
            chart(
                "lineChart",
                (24, 162, 860, 246),
                "Peak pressure against its usual gap to the other cylinders, %, minute by minute",
                "injector.minute",
                "injector.[Chosen cylinder]",
                "injector.kind",
                kinds,
            ),
            picture(
                (896, 160, 360, 246), "injector.[Three cylinders]", "Flames of the three cylinders in the chosen state"
            ),
            chart(
                "clusteredColumnChart",
                (24, 416, 860, 246),
                "Share of minutes at each change. The alarm starts at −3.3%, 1.2 times the largest drop in normal parts.",
                "injector.bin_pct",
                "injector.[Share of minutes]",
                "injector.kind",
                {**kinds, **off("legend")},
            ),
            chart(
                "clusteredBarChart",
                (896, 416, 360, 246),
                "Mean change by load, %",
                "injector.load",
                "injector.[Chosen cylinder]",
                "injector.kind",
                {**kinds, **off("legend")},
                labels=True,
            ),
        ],
    )
    yield (
        "New engine",
        "",
        [
            words(
                (28, 8, 1220, 80),
                ("A new engine with ten new faults: found, but badly named", 24, INK, True),
                (
                    "40 fault runs, opened once. 39 raised an alarm. The right system was named in 22 and the right fault in 11: both rules failed.",
                    12,
                    GREY,
                    False,
                ),
            ),
            *pick(24, 88, 400, "new_engine.load", "Load"),
            *pick(440, 88, 400, "new_engine.system", "Damaged system"),
            *pick(856, 88, 400, "new_engine.fault", "Fault", "Dropdown"),
            heat(
                (24, 162, 800, 330),
                "How far each sign moved from the normal run, %",
                "new_engine.fault",
                "new_engine.sign",
                "new_engine.[Change of sign]",
                "Sign colour",
                "Sign text",
            ),
            heat(
                (836, 162, 420, 176),
                "True system (rows), named system (columns)",
                "new_engine.system",
                "new_engine.named_system",
                "new_engine.[Runs]",
                None,
                None,
            ),
            chart(
                "clusteredBarChart",
                (836, 346, 420, 316),
                "Right system named, share of runs",
                "new_engine.fault",
                "new_engine.[Right system named]",
                look=one(CYAN),
                sort=("new_engine.[Right system named]", "Descending"),
                labels=True,
            ),
            chart(
                "clusteredColumnChart",
                (24, 500, 420, 162),
                "Found and named, by load",
                "new_engine.load",
                ["new_engine.[Faults found]", "new_engine.[Right system named]"],
                look={
                    "dataPoint": [
                        {"properties": {"fill": colour(c)}, "selector": {"metadata": f"new_engine.{m}"}}
                        for m, c in (("Faults found", GREY), ("Right system named", CYAN))
                    ]
                },
                low=0,
                high=1,
            ),
            words(
                (456, 500, 368, 162),
                ("Why the names are wrong", 12, INK, True),
                (
                    "Six of the ten faults lose 19 to 48% of the power and look almost the same. The method calls most of them an early exhaust valve. Each file holds one short snapshot, and how it was made cannot be checked. A shortlist made later may say cannot tell: 17 of its 18 answers held the right fault.",
                    11,
                    GREY,
                    False,
                ),
            ),
        ],
    )
    yield (
        "More engines",
        "",
        [
            words(
                (28, 12, 1220, 100),
                ("The same idea on six engines and a truck fleet", 26, INK, True),
                (
                    "An engine against its own normal. Full bar: rules written before the result, red is a fail. Ring: a later method on data already seen, unless it says: new rule.",
                    12,
                    GREY,
                    False,
                ),
            ),
            *pick(24, 88, 700, "engine_tests.faults", "Kind of fault"),
            *pick(740, 88, 240, "engine_tests.first_rule", "First result"),
            picture((24, 158, 1156, 504), "engine_tests.[Scoreboard]", "Results on each engine, with passes and fails"),
        ],
    )
    yield (
        "mtu engines",
        "",
        [
            words(
                (28, 12, 1220, 100),
                ("What is a normal NOx level for an mtu engine?", 26, INK, True),
                (
                    "Grams of NOx per kg of CO2 in official EPA type tests, 2012 to 2026 (log scale). These are averages of healthy new engines, not recordings.",
                    12,
                    GREY,
                    False,
                ),
            ),
            *pick(24, 88, 340, "mtu.series", "Engine series"),
            *pick(380, 88, 520, "mtu.tier", "Emission stage"),
            picture(
                (20, 158, 880, 504),
                "mtu.[NOx lines]",
                "NOx level of each engine model. The ring is the 20V4000G94S with a working catalyst, the red dot after the chosen loss",
            ),
            words((944, 120, 320, 60), ("How many points does the catalyst lose?", 12, INK, True)),
            choose((944, 164, 320, 44), "loss.points_lost", "Choose how many points the catalyst loses"),
            number((936, 226, 320, 92), "loss.[New level]", INK),
            words((944, 312, 310, 54), ("g of NOx per kg of CO2 after the loss (calculated)", 11, GREY, False)),
            number((936, 372, 320, 92), "loss.[Rise]", RED),
            words((944, 458, 310, 54), ("above its normal level", 11, GREY, False)),
            alone(
                chart(
                    "clusteredColumnChart",
                    (936, 506, 320, 156),
                    "NOx level by points lost",
                    "loss.points_lost",
                    "loss.[New level]",
                    look=one(CYAN),
                    labels=True,
                    low=0,
                )
            ),
        ],
    )
    yield (
        "Fleet",
        "",
        [
            words(
                (28, 8, 1220, 80),
                ("Which trucks should the workshop check first?", 24, INK, True),
                (
                    "5,045 Scania trucks with one unnamed part; 142 needed a repair. The score is tested on trucks that it had never seen.",
                    12,
                    GREY,
                    False,
                ),
            ),
            *[
                words((18, 88, 400, 30), ("Share of trucks to check, %", 10, GREY, False)),
                choose((24, 112, 400, 40), "check.check_pct", "Share of trucks to check"),
            ],
            *pick(440, 88, 260, "trucks.truck_type", "Truck type"),
            *pick(716, 88, 540, "trucks.age_band", "Time in service (time steps)"),
            *[
                v
                for k, (m, t, c) in enumerate(
                    (
                        ("Repairs found", "of the repairs are found", CYAN),
                        ("Trucks to check", "trucks to check", INK),
                        ("Empty checks for each repair", "empty checks for each repair found", RED),
                        ("Better than chance", "better than checking at random", CYAN),
                    )
                )
                for v in (
                    number((24 + 312 * k, 160, 296, 84), f"trucks.[{m}]", c, 40),
                    words((32 + 312 * k, 238, 290, 36), (t, 11, INK, False)),
                )
            ],
            picture((24, 274, 1232, 168), "trucks.[Repair queue]", "Every repair at its place in the queue"),
            chart(
                "lineChart",
                (24, 446, 616, 216),
                "Repairs found when more trucks are checked",
                "gain.checked_pct",
                ["trucks.[With the score]", "trucks.[By chance]"],
                look={
                    "dataPoint": [
                        {"properties": {"fill": colour(c)}, "selector": {"metadata": f"trucks.{m}"}}
                        for m, c in (("With the score", CYAN), ("By chance", GREY))
                    ]
                },
                low=0,
                high=1,
            ),
            chart(
                "clusteredColumnChart",
                (652, 446, 604, 216),
                "Share of trucks that needed the repair, from the highest scores (1) to the lowest (10)",
                "trucks.tenth",
                "trucks.[Repair rate]",
                look=one(CYAN),
                labels=True,
                low=0,
            ),
        ],
    )

    def card(x, y, m, t, c):
        return [
            number((x, y, 270, 84), m, c, 40),
            words((x + 8, y + 78, 262, 60), (t, 11, INK, False)),
        ]

    yield (
        "Downtime",
        "ship_fleet.png",
        [
            words(
                (28, 12, 900, 100),
                ("13 in 100 emergency generators fail in an average year", 26, INK, True),
                (
                    "305 failures of 242 generators at US nuclear plants, 2013 to 2022. One outage lasts 33.9 hours on average.",
                    12,
                    GREY,
                    False,
                ),
            ),
            chart(
                "clusteredBarChart",
                (24, 112, 330, 150),
                "How they fail, 305 failures",
                "outages.failure",
                "outages.[Failures]",
                look=one(RED),
                sort=("outages.[Failures]", "Descending"),
                labels=True,
            ),
            *[
                v
                for k, (c, t) in enumerate(
                    (
                        ("fleet.generators", "Generators"),
                        ("hour_cost.cost_per_hour", "Cost of one hour out of service, your currency"),
                        ("prevented.prevented_pct", "Failures prevented, % (a guess until a field trial)"),
                    )
                )
                for v in (
                    words((738, 104 + 74 * k, 520, 30), (t, 11, GREY, False)),
                    choose((738, 130 + 74 * k, 520, 44), c, t),
                )
            ],
            *card(738, 340, "fleet.[Hours out per year]", "hours out of service per year", INK),
            *card(1000, 340, "fleet.[Cost per year]", "cost of those hours per year", RED),
            *card(738, 486, "fleet.[Saving per year]", "saved per year by prevented failures", CYAN),
            *card(
                1000,
                486,
                "fleet.[Worth per generator]",
                "the most to pay per generator per year for monitoring and false alarms",
                CYAN,
            ),
            visual(
                "card",
                (738, 618, 520, 40),
                "",
                {"Values": ["fleet.[Shown]"]},
                {"labels": [{"properties": {"fontSize": lit(11), "color": colour(GREY)}}], **off("categoryLabels")},
                alt="The numbers shown",
                clear=True,
            ),
        ],
    )
    yield (
        "Smoke",
        "smoke.png",
        [
            words(
                (28, 12, 860, 100),
                ("250 engines, drawn as their own smoke", 26, INK, True),
                (
                    "Each dot is one engine. Higher means more NOx for the same fuel burnt, at the same exhaust temperature (log scale).",
                    12,
                    GREY,
                    False,
                ),
            ),
            *pick(830, 18, 190, "families.model_year", "Model year", "Dropdown"),
            *pick(1036, 18, 220, "engines.nox_result", "Result", "Dropdown"),
            visual(
                "scatterChart",
                (500, 96, 764, 500),
                "",
                {
                    "Category": ["engines.engine"],
                    "X": ["engines.[Plume place]"],
                    "Y": ["engines.[Plume height]"],
                    "Series": ["families.recalled"],
                    "Tooltips": ["engines.[NOx level]", "engines.[Miles driven]"],
                },
                {
                    "dataPoint": [point("families.recalled", "Yes", RED), point("families.recalled", "No", CYAN)],
                    **off("legend"),
                    "categoryAxis": [{"properties": {**HIDE[0]["properties"], "start": lit(0.4), "end": lit(4.65)}}],
                    "bubbles": [{"properties": {"bubbleSize": lit(-12), "markerRangeType": text("auto")}}],
                    "fillPoint": [{"properties": {"show": lit(True)}}],
                    "valueAxis": [{"properties": {**HIDE[0]["properties"], "start": lit(-2.2), "end": lit(1.1)}}],
                    "y1AxisReferenceLine": [
                        {
                            "properties": {
                                "show": lit(True),
                                "displayName": text("Limit, 0.59 g per kg"),
                                "value": lit(round(math.log10(LIMIT), 4)),
                                "lineColor": colour(INK),
                                "style": text("dashed"),
                                "dataLabelShow": lit(False),
                            },
                            "selector": {"id": "1"},
                        }
                    ],
                },
                alt="NOx level of 250 engines in four groups",
                clear=True,
            ),
            *[
                words((548 + 178 * k, 596, 178, 64), (a, 12, c, True), (b, 10, GREY, False))
                for k, (a, b, c) in enumerate(
                    (
                        ("Recalled families", "tested 2011 to 2015", RED),
                        ("Other families", "tested 2011 to 2015", CYAN),
                        ("Training data", "2016 and 2018", CYAN),
                        ("Sealed test data", "2019 and 2021", CYAN),
                    )
                )
            ],
            words((668, 262, 190, 44), ("Limit, 0.59 g per kg", 10, INK, False)),
            number((20, 100, 190, 92), "engines.[Recalled above limit]", RED),
            words((28, 184, 196, 70), ("of recalled engines are above the limit", 11, INK, False)),
            number((230, 100, 150, 92), "engines.[Others above limit]", CYAN),
            words((238, 184, 190, 70), ("of the others tested in the same years", 11, INK, False)),
        ],
    )
    yield (
        "X-ray",
        "xray.png",
        [
            visual(
                "scatterChart",
                (0, 0, 720, 720),
                "",
                {
                    "Category": ["parts.part"],
                    "X": ["parts.[Across]"],
                    "Y": ["parts.[Up]"],
                    "Size": ["codes.[Engines with a code]"],
                },
                {
                    "dataPoint": [{"properties": {"fill": colour(AMBER)}}],
                    **off("legend"),
                    "categoryAxis": [{"properties": {**HIDE[0]["properties"], "start": lit(0), "end": lit(0.5625)}}],
                    "valueAxis": [{"properties": {**HIDE[0]["properties"], "start": lit(0), "end": lit(1)}}],
                    "bubbles": [{"properties": {"bubbleSize": lit(-16)}}],
                    "categoryLabels": [{"properties": {"show": lit(True), "color": colour(INK), "fontSize": lit(12)}}],
                },
                alt="Engine parts. A bigger spot means more engines with a stored fault code for that part",
                clear=True,
            ),
            words(
                (700, 12, 560, 110),
                ("Click a part of the engine", 26, INK, True),
                (
                    "A bigger spot means more engines with a stored fault code for that part. The list shows them, highest NOx first.",
                    12,
                    GREY,
                    False,
                ),
            ),
            *pick(700, 112, 270, "engines.test_group", "Group of engines", "Dropdown"),
            *pick(986, 112, 270, "engines.nox_result", "Result", "Dropdown"),
            chart(
                "clusteredBarChart",
                (700, 182, 556, 268),
                "Engines with a stored code, by part",
                "codes.part",
                "codes.[Engines with a code]",
                look=one(AMBER),
                sort=("codes.[Engines with a code]", "Descending"),
                labels=True,
            ),
            visual(
                "tableEx",
                (700, 456, 556, 206),
                "",
                {
                    "Values": [
                        "engines.engine",
                        "engines.[Miles driven]",
                        "engines.[NOx level]",
                        "engines.nox_pass_ratio",
                    ]
                },
                grid(),
                ("engines.[NOx level]", "Descending"),
                {
                    "engines.engine": "Engine",
                    "engines.[Miles driven]": "Miles",
                    "engines.[NOx level]": "NOx (g/kg)",
                    "engines.nox_pass_ratio": "Official pass ratio",
                },
                alt="Engines with a code for the chosen part",
            ),
        ],
    )
    yield (
        "NOx prints",
        "",
        [
            words(
                (28, 12, 1220, 100),
                ("Every engine has its own NOx print", 26, INK, True),
                (
                    "Pick an engine on the left. Once around the circle is its whole trip. Longer rays mean more NOx. Red is above the limit, which is the dashed ring. Grey is a cold catalyst.",
                    12,
                    GREY,
                    False,
                ),
            ),
            *pick(24, 88, 225, "engines.test_group", "Group of engines", "Dropdown"),
            *pick(265, 88, 225, "engines.nox_result", "Result", "Dropdown"),
            visual(
                "tableEx",
                (24, 160, 470, 502),
                "",
                {"Values": ["engines.nox_print", "engines.engine", "engines.[NOx level]"]},
                grid(84),
                ("engines.[NOx level]", "Descending"),
                {"engines.nox_print": "Print", "engines.engine": "Engine", "engines.[NOx level]": "NOx (g/kg)"},
                alt="All engines with their prints",
            ),
            picture((482, 104, 520, 546), "engines.[Big print]", "NOx print of the chosen engine"),
            chart(
                "clusteredBarChart",
                (1000, 410, 256, 252),
                "Engines by NOx level (g per kg)",
                "engines.level_band",
                "engines.[Engines]",
                look=one(CYAN),
                labels=True,
            ),
            visual(
                "card",
                (996, 110, 272, 290),
                "",
                {"Values": ["engines.[Story]"]},
                {
                    "labels": [{"properties": {"fontSize": lit(14), "color": colour(INK)}}],
                    **off("categoryLabels"),
                    "wordWrap": [{"properties": {"show": lit(True)}}],
                },
                alt="Facts about the chosen engine",
                clear=True,
            ),
        ],
    )
    yield (
        "Lamp wall",
        "",
        [
            words(
                (28, 12, 1220, 100),
                ("Out of 100 checks, how many raise the alarm?", 26, INK, True),
                (
                    "Pick a fault. Each lamp is one half-hour check on 61 engines that the model had never seen. The faults are simulated: they were added to real recordings.",
                    12,
                    GREY,
                    False,
                ),
            ),
            visual(
                "slicer",
                (24, 112, 1232, 64),
                "",
                {"Values": ["detection.fault"]},
                {
                    "data": [{"properties": {"mode": text("Basic")}}],
                    "general": [{"properties": {"orientation": lit("1D")}}],
                    "selection": [{"properties": {"singleSelect": lit(True)}}],
                    **off("header"),
                    "items": [
                        {"properties": {"fontColor": colour(INK), "background": colour("#16252F"), "textSize": lit(11)}}
                    ],
                },
                alt="Choose a fault",
                clear=True,
            ),
            alone(
                chart(
                    "lineChart",
                    (860, 186, 396, 296),
                    "Checks flagged as the catalyst loses more points",
                    "losses.points",
                    "losses.[Flagged]",
                    "losses.method",
                    methods("losses"),
                    low=0,
                    high=1,
                )
            ),
            alone(
                chart(
                    "clusteredColumnChart",
                    (24, 494, 1232, 168),
                    "Every fault and method, share of checks flagged",
                    "detection.fault",
                    "detection.[Checks flagged]",
                    "detection.method",
                    methods("detection"),
                    labels=True,
                    low=0,
                    high=1,
                )
            ),
            picture(
                (24, 180, 826, 308),
                "detection.[Lamp wall]",
                "Lamps lit by NOxPrint, by the engine's own normal alone and by a fixed limit",
            ),
        ],
    )


EVERYWHERE = {"engines.test_group": "Group of truck engines", "families.recalled": "Recalled truck family"}


def panel_filter(name, column, words):
    """A filter in Power BI's own panel on the right. It starts with everything chosen."""
    return {
        "name": re.sub(r"\W", "_", name),
        "displayName": words,
        "field": field(column)["field"],
        "type": "Categorical",
        "howCreated": "User",
    }


def frame(title, on):
    """What every page has at the bottom: the pages, the filters that are on, and a button to clear them."""

    def style(**p):
        return [{"properties": p}]

    nav = visual(
        "pageNavigator",
        (20, 666, 890, 48),
        objects={
            "layout": style(orientation=lit(0), rowCount=lit(2), columnCount=lit(9), cellPadding=lit(4)),
            "text": [{"properties": {"fontSize": lit(8)}, "selector": {"id": "default"}}],
        },
        alt="Pages",
    )
    table = next(iter(on)).split(".")[0]
    state = visual(
        "card",
        (916, 664, 250, 52),
        "",
        {"Values": [f"{table}.[Filters on {title}]"]},
        {
            "labels": style(fontSize=lit(9), color=colour(AMBER)),
            "wordWrap": style(show=lit(True)),
            **off("categoryLabels"),
        },
        alt="Which filters are on",
        clear=True,
    )
    button = visual(
        "actionButton",
        (1172, 672, 88, 36),
        objects={
            "icon": [{"properties": {"show": lit(False)}}],
            "text": [
                {"properties": {"show": lit(True)}},
                {
                    "properties": {"text": text("Clear filters"), "fontColor": colour(INK), "fontSize": lit(9)},
                    "selector": {"id": "default"},
                },
            ],
            "outline": [{"properties": {"lineColor": colour(AMBER)}, "selector": {"id": "default"}}],
        },
        alt="Clear all filters of this page",
        clear=True,
    )
    button["visual"]["visualContainerObjects"]["visualLink"] = style(show=lit(True), type=text("ClearAllSlicers"))
    return nav, state, button


def report(root):
    d = root / "definition"
    res = root / "StaticResources/RegisteredResources"
    res.mkdir(parents=True)
    (d / "pages").mkdir(parents=True)

    def dump(p, o):
        return (
            p.parent.mkdir(parents=True, exist_ok=True),
            p.write_text(json.dumps(o, indent=1, ensure_ascii=False), encoding="utf8"),
        )

    dump(
        root / "definition.pbir",
        {"version": "4.0", "datasetReference": {"byPath": {"path": "../NOxPrint.SemanticModel"}}},
    )
    dump(
        res / "theme.json",
        {
            "name": "theme.json",
            "dataColors": SIX,
            "background": PANEL,
            "foreground": INK,
            "tableAccent": CYAN,
            "textClasses": {
                "label": {"fontFace": "Segoe UI", "color": INK},
                "title": {"fontFace": "Segoe UI Semibold", "color": INK},
                "callout": {"fontFace": "Segoe UI Semibold", "color": INK},
            },
            "visualStyles": {  # cards of the Filters panel: amber when the filter is on
                "page": {
                    "*": {
                        "filterCard": [
                            {
                                "$id": state,
                                "backgroundColor": {"solid": {"color": back}},
                                "foregroundColor": {"solid": {"color": ink}},
                                "inputBoxColor": {"solid": {"color": back}},
                                "borderColor": {"solid": {"color": edge}},
                                "border": True,
                                "transparency": 0,
                            }
                            for state, back, ink, edge in (
                                ("Applied", "#4A3312", INK, AMBER),
                                ("Available", PANEL, INK, "#2B414D"),
                            )
                        ]
                    }
                }
            },
        },
    )
    shots = [b for _, b, _ in pages() if b]
    for b in shots:
        shutil.copy(PICTURES / b, res / b)
    dump(d / "version.json", {"$schema": SCHEMA + "versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    dump(
        d / "report.json",
        {
            "$schema": SCHEMA + "report/1.0.0/schema.json",
            "themeCollection": {
                "customTheme": {"name": "theme.json", "reportVersionAtImport": "5.55", "type": "RegisteredResources"}
            },
            "layoutOptimization": "None",
            "filterConfig": {"filters": [panel_filter(c.replace(".", "_"), c, w) for c, w in EVERYWHERE.items()]},
            "resourcePackages": [
                {
                    "name": "RegisteredResources",
                    "type": "RegisteredResources",
                    "items": [
                        {"name": "theme.json", "path": "theme.json", "type": "CustomTheme"},
                        *({"name": b, "path": b, "type": "Image"} for b in shots),
                    ],
                }
            ],
        },
    )
    names = []
    for title, back, items in pages():
        n = re.sub(r"\W", "_", title.lower())
        names.append(n)
        ground = {"color": colour(GROUND), "transparency": lit(0)}
        if back:
            ground["image"] = {
                "image": {
                    "name": text(back),
                    "url": {
                        "expr": {
                            "ResourcePackageItem": {
                                "PackageName": "RegisteredResources",
                                "PackageType": 1,
                                "ItemName": back,
                            }
                        }
                    },
                    "scaling": text("Fit"),
                }
            }
        on = page_filters(items)
        ids = range(len(items))
        apart = [
            {"source": f"{n}_{a}", "target": f"{n}_{b}", "type": "NoFilter"}
            for b in ids
            if items[b].pop("alone", False)
            for a in ids
            if items[a]["visual"]["visualType"] == "slicer"
        ]
        dump(
            d / f"pages/{n}/page.json",
            {
                "$schema": SCHEMA + "page/1.0.0/schema.json",
                **({"visualInteractions": apart} if apart else {}),
                "name": n,
                "displayName": title,
                "displayOption": "FitToPage",
                "height": 720,
                "width": 1280,
                "filterConfig": {"filters": [panel_filter(f"{n}_{c}", c, w) for c, w in on.items()]},
                "objects": {
                    "background": [{"properties": ground}],
                    "outspace": [{"properties": {"color": colour(GROUND), "transparency": lit(0)}}],
                },
            },
        )
        for i, v in enumerate([*items, *frame(title, on)]):
            v["position"].update(z=i * 1000, tabOrder=i * 1000)
            dump(
                d / f"pages/{n}/visuals/{n}_{i}/visual.json",
                {"$schema": SCHEMA + "visualContainer/1.0.0/schema.json", "name": f"{n}_{i}", **v},
            )
    dump(
        d / "pages/pages.json",
        {"$schema": SCHEMA + "pagesMetadata/1.0.0/schema.json", "pageOrder": names, "activePageName": names[0]},
    )


if __name__ == "__main__":
    database.require_rebuild()
    tabs, answers = fill()
    print("\n\n".join(answers))
    (HERE / "data").mkdir(exist_ok=True)
    same = all(
        (HERE / "data" / f"{n}.csv").exists()
        and (HERE / "data" / f"{n}.csv").read_bytes() == t.to_csv(index=False, lineterminator="\r\n").encode()
        for n, t in tabs.items()
    )
    for n, t in tabs.items():
        (HERE / "data" / f"{n}.csv").write_bytes(t.to_csv(index=False, lineterminator="\r\n").encode())
    shutil.rmtree(HERE / "NOxPrint.Report", ignore_errors=True)
    shutil.rmtree(HERE / "NOxPrint.SemanticModel/definition", ignore_errors=True)
    if not same:
        shutil.rmtree(
            HERE / "NOxPrint.SemanticModel", ignore_errors=True
        )  # the data saved inside the project would be old
    model(tabs, HERE / "NOxPrint.SemanticModel")
    report(HERE / "NOxPrint.Report")
    shutil.rmtree(HERE / "NOxPrint dashboard.Report", ignore_errors=True)
    dashboard.report(sys.modules[__name__], HERE / "NOxPrint dashboard.Report")
    for name in ("NOxPrint", "NOxPrint dashboard"):
        start = {"version": "1.0", "artifacts": [{"report": {"path": f"{name}.Report"}}]}
        (HERE / f"{name}.pbip").write_text(json.dumps(start | {"settings": {"enableAutoRecovery": True}}))
    print(
        f"\n{sum(len(t) for t in tabs.values())} rows in {len(tabs)} tables. Open {HERE / 'NOxPrint.pbip'} in Power BI Desktop{'' if same else ', press Refresh, then save'}."
    )
