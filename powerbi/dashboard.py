"""The report to present: eight dark pages, each with one machine that is cut open and runs in 3D.

Every page has the same frame: pages and filters on the left, the finding in one sentence, the 3D scene over the whole page, at most three
key numbers under it and one or two large charts on the right. The 3D visual is our own: visual/engine3d.js with the Blender models."""

import copy
import json
import re
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
GUID = "engineScene3D7F21A9"
LIMIT = json.loads((HERE.parent / "experiments/peer_limit.json").read_text())["limit_95"]
# the palette: near-black charcoal for the page, charcoal for what you can press, gold for what matters most
CHARCOAL, PURPLE, GOLD = "#2C2830", "#4B4650", "#F3BF4C"  # PURPLE is now a warm grey line colour
INK, SOFT, GROUND, CARD, RAIL, LINE = "#FFFFFF", "#BDB8C2", "#141216", "#221F25", "#0C0B0D", "#3A363E"
BOX = "#1B181D"  # the box of the title, darker than the page
HOT, COLD, GOOD, GREY, LILAC = "#FF6B4A", "#6FB4E8", "#3FD1A8", "#8C8791", "#D3D6DC"  # LILAC is now silver
FONT = "Bahnschrift"
FAILED = {  # what each failed rule asked for, in plain words
    "3": "Trucks: NOx rises with the miles driven",
    "C3": "Trucks: a truck's own past improves the score",
    "S1": "Ship log 2022: find an added 25\u00b0 (needed 80%)",
    "S3": "Ship sensors: find an added 25\u00b0 (needed 80%)",
    "S5": "Ship log, new method: find 25\u00b0 (needed 80%)",
    "B3": "Test engine: name the right fault (needed 8)",
    "U3": "Second engine: name the right system (needed 26)",
    "U4": "Second engine: name the right fault",
    "L2": "Petrol engine: no alarm on good parts (max. 2)",
}
RESULT = {"3": "no clear link in 53 engines", "C3": "no clear gain", "S1": "found 14%", "S3": "found 6%", "S5": "found 38%", "B3": "6 of 13", "U3": "22 of 40", "U4": "11 of 40", "L2": "alarm on 16 of 19"}  # fmt: skip


def rules():
    """Every rule that was locked before its result, from the result files."""
    about = {
        "Trucks": ("recall_result", "fleet_sealed"),
        "Ship": ("ship_result", "ship_sensor_result", "ship_recent_normal", "ship_later_years"),
        "Test engines": ("marine_result", "unseen_engine_result", "injector_result", "second_engine_sealed"),
    }
    out = [
        dict(rule=m[1], about=a, passed=int(m[3] == "PASS"), what=FAILED.get(m[1], ""), result=RESULT.get(m[1], " ".join(m[2].replace("->", "").split())))
        for a, names in about.items()
        for n in names
        for m in re.finditer(
            r"^(\w+) (.*)\b(PASS|FAIL)\b", (HERE.parent / f"experiments/{n}.txt").read_text(encoding="utf8"), re.M
        )
    ]  # fmt: skip
    assert (len(out), sum(r["passed"] for r in out)) == (29, 20)
    assert {r["rule"] for r in out if not r["passed"]} == set(FAILED)
    return pd.DataFrame(out)


# ---- measures ----
SVG = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {} {}' font-family='" + FONT + "'>"


def safe(dax):
    return f'SUBSTITUTE({dax}, "%", "%25")'


def number(title, shown, note):
    """One key number, drawn as a picture: title, number, note. shown and note are DAX."""
    return (
        f"\"{SVG.format(188, 92)}<rect width='4' height='92' fill='%23F3BF4C'/><text x='14' y='23' font-size='14.5' fill='%23{SOFT[1:]}'>{title}</text><text x='13' y='58' font-size='33' font-weight='700' fill='%23F3BF4C'>\" & "
        f"{safe(shown)} & \"</text><text x='14' y='80' font-size='13.5' fill='%23{SOFT[1:]}'>\" & {safe(note)} & \"</text></svg>\""
    )


def sentence(dax):
    """The finding, drawn as text so that it starts at the left edge. dax ends with RETURN and the words."""
    before, after = dax.rsplit("RETURN ", 1)
    return f"""{before}VAR says = {after} RETURN "{SVG.format(1036, 32)}<text x='1' y='22' font-size='19.5' fill='%23ECE4F3'>" & {safe("says")} & "</text></svg>\""""


EACH = 'ADDCOLUMNS(FILTER(VALUES(cylinders[no]), NOT ISBLANK([Gap])), "g", [Gap])'
HOLES = 'VAR k = SELECTEDVALUE(injector[kind], "Two holes blocked") '
PROBLEM = 'VAR f = SELECTEDVALUE(detection[fault], "Catalyst loses 5 points") '


def flagged(method):
    return f'CALCULATE(MAX(detection[flagged_pct]), REMOVEFILTERS(detection), detection[method] = "{method}", detection[fault] = f)'  # fmt: skip


def found_by(method):
    return PROBLEM + "RETURN " + number(method, f'{flagged(method)} & " of 100"', '"checks raise an alarm"')


METHODS = {"NOxPrint": HOT, "Own normal only": GREY, "Fixed limit": COLD}
BENCH = "VAR n = COUNTROWS(bench) RETURN "
SHARE = "VAR share = SELECTEDVALUE(shares[share], 5) "


def first(dax):
    return f"VAR pick = TOPN(ROUND(COUNTROWS(trucks) * share / 100, 0), trucks, trucks[score], DESC, trucks[place], ASC) VAR hit = SUMX(pick, trucks[repair]) RETURN {dax}"  # fmt: skip


MEASURES = {
    "ship_log": {
        "Gap": ("MEDIAN(ship_log[gap_c])", "+0;\u22120;0"),
        "Rounds": ("DISTINCTCOUNT(ship_log[round])", "#,0"),
        "Widest gap": (f"MAXX({EACH}, ABS([g]))", "0"),
        "Rounds far off": ("DIVIDE(CALCULATE([Rounds], FILTER(ship_log, ABS(ship_log[gap_c]) >= 25)), [Rounds])", "0%"),
        "Gap back": ('VAR g = [Gap] VAR f = MIN(1, ABS(g) / 25) VAR warm = g > 0 RETURN IF(ISBLANK(g), BLANK(), "rgb(" & ROUND(44 + f * (IF(warm, 243, 90) - 44), 0) & "," & ROUND(40 + f * (IF(warm, 191, 170) - 40), 0) & "," & ROUND(48 + f * (IF(warm, 76, 230) - 48), 0) & ")")', ""),
        "Gap ink": ('IF([Gap] >= 9, "#2C2830", "#FFFFFF")', ""),
        "Finding": (sentence(
            f"VAR t = {EACH} VAR hot = TOPN(1, t, [g], DESC) VAR cold = TOPN(1, t, [g], ASC) VAR h = MAXX(hot, [g]) VAR c = MINX(cold, [g]) RETURN "
            'IF(COUNTROWS(t) = 1, "Cylinder " & MAXX(t, cylinders[no]) & " runs " & FORMAT(ABS(h), "0") & "\u00b0 " & IF(h >= 0, "hotter", "cooler") & " than the other five.", '
            '"Cylinder " & MAXX(hot, cylinders[no]) & " runs " & FORMAT(h, "0") & "\u00b0 hotter than the others, cylinder " & MINX(cold, cylinders[no]) & " runs " & FORMAT(-c, "0") & "\u00b0 cooler. The cause is not known.")'), ""),
        "Card rounds": (number("Rounds checked", 'FORMAT([Rounds], "#,0")', '"one round each hour"'), ""),
        "Card widest": (number("Widest cylinder gap", 'FORMAT([Widest gap], "0") & "\u00b0C"', '"against the other five"'), ""),
        "Card far": (number("Far off, 25\u00b0 or more", 'FORMAT([Rounds far off], "0%")', '"of the rounds"'), ""),
    },
    "injector": {
        "Pressure": (HOLES + 'RETURN CALCULATE([Peak pressure change], injector[kind] = k, injector[cylinder] = "Cylinder 3")', "+0.0;\u22120.0;0.0"),
        "Shown change": (HOLES + "RETURN CALCULATE([Peak pressure change], injector[kind] = k)", "+0.0;\u22120.0;0.0"),
        "Chosen kind": ('SELECTEDVALUE(injector[kind], "Two holes blocked")', ""),
        "Finding injector": (sentence(HOLES + 'VAR v = FORMAT(ABS([Pressure]), "0.0") RETURN SWITCH(TRUE(), k = "Normal", "With a clean injector all three cylinders stay close to their usual pressure.", k = "Other fault", "With any other fault the cylinders hardly move apart. So this sign points to the injector.", k & ": cylinder 3 loses " & v & "% peak pressure and the other two take over its work.")'), ""),
        "Card pressure": (number("Cylinder 3", 'FORMAT([Pressure], "+0.0;\u22120.0;0.0") & "%"', '"peak pressure"'), ""),
        "Card steps": (number("Load steps found", 'SUBSTITUTE(CALCULATE(MAX(engine_tests[first_words]), engine_tests[place] = 1), " load steps", "")', '"both blocked runs"'), ""),
        "Card others": (number("Wrong alarms", 'SUBSTITUTE(CALCULATE(MAX(engine_tests[also]), engine_tests[place] = 1), "Other parts with an alarm: ", "")', '"parts without this fault"'), ""),
    },
    "detection": {
        "Chosen problem": ('SELECTEDVALUE(detection[fault], "Catalyst loses 5 points")', ""),
        "By NOxPrint": ('CALCULATE(MAX(detection[flagged_pct]), detection[method] = "NOxPrint")', "0"),
        "By the limit": ('CALCULATE(MAX(detection[flagged_pct]), detection[method] = "Fixed limit")', "0"),
        "Card NOxPrint": (found_by("NOxPrint"), ""),
        "Card own normal": (found_by("Own normal only"), ""),
        "Card fixed limit": (found_by("Fixed limit"), ""),
        "Finding NOx": (sentence(PROBLEM + f'RETURN IF(f = "Nothing added", "Nothing is wrong here. NOxPrint still raises " & {flagged("NOxPrint")} & " false alarm in 100 checks, a fixed limit " & {flagged("Fixed limit")} & ".", f & " (simulated): NOxPrint flags " & {flagged("NOxPrint")} & " of 100 checks, a fixed limit only " & {flagged("Fixed limit")} & ".")'), ""),
    },
    "bench": {
        "Fault alarms": ("SUM(bench[alarm])", "0"),
        "Fault runs": ("COUNTROWS(bench)", "0"),
        "Right name": ("SUM(bench[named_right])", "0"),
        "Wrong name": ("SUM(bench[alarm]) - SUM(bench[named_right])", "0"),
        "Missed": ("COUNTROWS(bench) - SUM(bench[alarm])", "0"),
        "Run result": ('IF(COUNTROWS(bench) > 0, IF(SUM(bench[alarm]) = 0, "missed", AVERAGE(bench[minutes_to_alarm]) & " min"))', ""),
        "Run back": ('IF(COUNTROWS(bench) > 0, IF(SUM(bench[alarm]) = 0, "#D9513A", IF(SUM(bench[named_right]) = 1, "#1E9E7C", "#55505A")))', ""),
        "Run ink": ('"#FFFFFF"', ""),
        "Card found": (BENCH + number("Damage found", '[Fault alarms] & " of " & n', '"runs raised an alarm"'), ""),
        "Card named": (BENCH + number("Right part named", '[Right name] & " of " & n', '"at the first try"'), ""),
        "Card normal": (BENCH + number("False alarms", 'SUM(bench[false_alarm]) & " of " & n', '"runs without damage"'), ""),
        "Finding faults": (sentence('VAR n = COUNTROWS(bench) RETURN "Real damage raised an alarm in " & [Fault alarms] & " of " & n & " runs. The right part was named in only " & [Right name] & ": naming needs more work."'), ""),
    },
    "trucks": {
        "Checked": (SHARE + first("COUNTROWS(pick)"), "#,0"),
        "Found repairs": (SHARE + first("hit + 0"), "0"),
        "Repairs": ("SUM(trucks[repair])", "0"),
        "Picked": (SHARE + "VAR fleet = ALLSELECTED(trucks) VAR pick = TOPN(ROUND(COUNTROWS(fleet) * share / 100, 0), fleet, trucks[score], DESC, trucks[place], ASC) RETURN COUNTROWS(INTERSECT(trucks, pick)) + 0", "0"),
        "Your choice": (SHARE + "VAR here = MAX(gain[checked_pct]) RETURN IF(here = ROUND(share / 4, 0) * 4, [With the score])", "0%"),
        "Share picked": ("SELECTEDVALUE(shares[share], 5)", "0"),
        "Rate": ("AVERAGE(trucks[repair])", "0.0%"),
        "Rate back": ('VAR f = MIN(1, [Rate] / 0.06) RETURN IF(ISBLANK([Rate]), BLANK(), "rgb(" & ROUND(44 + 199 * f, 0) & "," & ROUND(40 + 151 * f, 0) & "," & ROUND(48 + 28 * f, 0) & ")")', ""),
        "Rate ink": ('IF([Rate] >= 0.02, "#2C2830", "#FFFFFF")', ""),
        "Card checked": (number("Trucks to check", 'FORMAT([Checked], "#,0")', '"of " & FORMAT(COUNTROWS(trucks), "#,0")'), ""),
        "Card repairs": (number("Repairs found", '[Found repairs] & " of " & [Repairs]', 'FORMAT(DIVIDE([Found repairs], [Repairs]), "0%") & " of all repairs"'), ""),
        "Card chance": (number("Better than chance", 'FORMAT(DIVIDE(DIVIDE([Found repairs], [Checked]), [Rate]), "0.0") & " times"', '"repairs per check"'), ""),
        "Finding trucks": (sentence(SHARE + 'RETURN "Check the first " & share & "%, " & FORMAT([Checked], "#,0") & " trucks, and you find " & [Found repairs] & " of " & [Repairs] & " repairs. By chance it would be " & ROUND([Repairs] * share / 100, 0) & "."'), ""),
    },
    "mtu": {
        "Level": ("AVERAGE(mtu[g_per_kg])", "0.00"),
        "Card tests": (number("Official type tests", "COUNTROWS(mtu)", '"of new mtu engines"'), ""),
        "Card lowest": (number("Lowest NOx level", 'FORMAT(MIN(mtu[g_per_kg]), "0.00")', '"g per kg of CO2"'), ""),
        "Card above": (number("Above the truck limit", f'COUNTROWS(FILTER(mtu, mtu[g_per_kg] > {LIMIT})) + 0 & " of " & COUNTROWS(mtu)', f'"limit {LIMIT:.2f} g per kg"'), ""),
        "Finding mtu": (sentence('RETURN "The truck limit does not fit: every mtu engine needs its own normal. Running data from mtu engines I do not have."'), ""),
    },
    "sql_steps": {
        "Finding SQL": (sentence('VAR n = COUNTROWS(sql_steps) RETURN IF(n = 1, MAX(sql_steps[data]) & ": " & FORMAT(SUM(sql_steps[rows_in]), "#,0") & " rows in, " & FORMAT(SUM(sql_steps[rows_out]), "#,0") & " rows out. " & MAX(sql_steps[why]) & ".", "PostgreSQL cleans the raw files. No row disappears without a written reason.")'), ""),
    },
    "asks": {
        "Answer": (f'"{SVG.format(848, 290)}" & CALCULATE(MAX(asks[picture]), asks[page] = SELECTEDVALUE(asks[page], "Engine queue")) & "</svg>"', ""),
    },
    "rules": {
        "Rules passed": ("SUM(rules[passed]) + 0", "0"),
        "Rules failed": ("COUNTROWS(rules) - SUM(rules[passed])", "0"),
        "Card passed": (number("Passed", '[Rules passed] & " of " & COUNTROWS(rules)', '"rules"'), ""),
        "Card failed": (number("Failed", '[Rules failed] & " of " & COUNTROWS(rules)', '"and I show them all"'), ""),
        "Card locked": (number("Written before", '"all " & COUNTROWS(rules)', '"no rule changed later"'), ""),
        "Finding proof": (sentence('RETURN "I wrote " & COUNTROWS(rules) & " pass marks before I saw the results. " & [Rules passed] & " were passed, " & [Rules failed] & " failed."'), ""),
        "Failed list": (
            f"""VAR bad = FILTER(rules, rules[passed] = 0) RETURN "{SVG.format(424, 594)}<text x='20' y='34' font-size='18' font-weight='700' fill='%23FFFFFF'>" & IF(COUNTROWS(bad) > 0, "What did not work", "This rule was passed") & "</text>" & """
            f"""CONCATENATEX(bad, VAR i = RANKX(bad, rules[about] & rules[rule], , ASC) RETURN "<circle cx='27' cy='" & (10 + 59 * i) & "' r='6' fill='%23FF5A2B'/><text x='46' y='" & (10 + 59 * i) & "' font-size='15.5' fill='%23FFFFFF'>" & {safe("rules[what]")} & "</text><text x='46' y='" & (31 + 59 * i) & "' font-size='15' fill='%23FFA27A'>" & {safe("rules[result]")} & "</text>") & IF(COUNTROWS(bad) = 0, "<text x='20' y='70' font-size='15.5' fill='%23DCE5F3'>" & {safe("MAX(rules[result])")} & "</text>") & "</svg>\"""",
            "",
        ),
    },
}  # fmt: skip
IMAGES = {m for t in MEASURES.values() for m in t if m.startswith(("Card", "Finding", "Answer", "Failed list"))}


# ---- the report ----
def visual_3d(kit, root):
    """Puts our own visual into the report, in the form that Power BI itself writes."""
    models = {f.stem: json.loads(f.read_text()) for f in sorted((HERE / "visual").glob("*.json"))}
    code = (HERE / "visual/engine3d.js").read_text(encoding="utf8")
    about = dict(name="engine3d", displayName="Engine in 3D", guid=GUID, visualClassName="Scene", version="1.0.0.0", description="Live 3D scenes of NOxPrint", supportUrl="", gitHubUrl="")  # fmt: skip
    who, file = {"name": "Raj Modi", "email": ""}, f"{GUID}.pbiviz.json"

    def kind(name):
        return {"type": {name: True}}

    able = {
        "dataRoles": [
            {"displayName": "Rows", "name": "rows", "kind": "GroupingOrMeasure"},
            {"displayName": "Chosen button", "name": "pick", "kind": "Measure"},
        ],
        "dataViewMappings": [
            {"table": {"rows": {"select": [{"for": {"in": "rows"}}, {"bind": {"to": "pick"}}], "dataReductionAlgorithm": {"top": {"count": 1000}}}}}
        ],
        "objects": {"scene": {"properties": {"page": kind("text"), "ground": kind("text")}}},
        "supportsEmptyDataView": True,
        "privileges": [],
    }  # fmt: skip
    dot = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
    body = {
        "visual": about,
        "apiVersion": "5.1.0",
        "author": who,
        "assets": {"icon": ""},
        "stringResources": {},
        "capabilities": able,
        "content": {
            "js": f"(() => {{ const GUID = '{GUID}', MODELS = {json.dumps(models)};\n{code}}})();",
            "css": "",
            "iconBase64": f"data:image/png;base64,{dot}",
        },
        "visualEntryPoint": "",
    }
    folder = root / "CustomVisuals" / GUID
    (folder / "resources").mkdir(parents=True)
    (folder / "resources" / file).write_text(json.dumps(body), encoding="utf8")
    part = {"resourceId": "rId0", "sourceType": 5, "file": f"resources/{file}"}
    pack = {"version": "1.0.0.0", "author": who, "resources": [part], "visual": about, "metadata": {"pbivizjson": {"resourceId": "rId0"}}}  # fmt: skip
    (folder / "package.json").write_text(json.dumps(pack), encoding="utf8")
    item = {"name": file, "path": file, "type": "CustomVisualMetadata"}
    return {"name": GUID, "type": "CustomVisual", "items": [item]}


def report(kit, root):
    lit, text, colour, visual, picture = kit.lit, kit.text, kit.colour, kit.visual, kit.picture

    def style(**p):
        return [{"properties": p}]

    def state(name, **p):
        return {"properties": p, "selector": {"id": name}}

    d, res = root / "definition", root / "StaticResources/RegisteredResources"
    res.mkdir(parents=True)

    def dump(p, o):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(o, indent=1, ensure_ascii=False), encoding="utf8")

    dump(
        root / "definition.pbir",
        {"version": "4.0", "datasetReference": {"byPath": {"path": "../NOxPrint.SemanticModel"}}},
    )
    face = {k: {"fontFace": FONT, "color": INK} for k in ("label", "title", "callout")}
    dump(
        res / "theme.json",
        {
            "name": "theme.json",
            "dataColors": [GOLD, LILAC, GOOD, HOT, GREY, COLD],
            "background": CARD,
            "foreground": INK,
            "tableAccent": GOLD,
            "visualStyles": {  # the Filters panel on the right, in the colours of the report
                "*": {
                    "*": {
                        "outspacePane": [
                            {
                                "backgroundColor": {"solid": {"color": RAIL}},
                                "foregroundColor": {"solid": {"color": INK}},
                                "borderColor": {"solid": {"color": PURPLE}},
                                "transparency": 0,
                                "titleSize": 14,
                                "headerSize": 12,
                                "fontFamily": FONT,
                            }
                        ],
                        "filterCard": [
                            {
                                "$id": k,
                                "backgroundColor": {"solid": {"color": c}},
                                "foregroundColor": {"solid": {"color": INK}},
                                "inputBoxColor": {"solid": {"color": CHARCOAL}},
                                "border": True,
                                "borderColor": {"solid": {"color": PURPLE}},
                                "transparency": 0,
                                "textSize": 11,
                                "fontFamily": FONT,
                            }
                            for k, c in (("Available", CARD), ("Applied", PURPLE))
                        ],
                    }
                }
            },
            "textClasses": face,
        },
    )
    dump(d / "version.json", {"$schema": kit.SCHEMA + "versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    pack = {
        "name": "RegisteredResources",
        "type": "RegisteredResources",
        "items": [{"name": "theme.json", "path": "theme.json", "type": "CustomTheme"}],
    }
    dump(
        d / "report.json",
        {
            "$schema": kit.SCHEMA + "report/1.0.0/schema.json",
            "themeCollection": {
                "customTheme": {"name": "theme.json", "reportVersionAtImport": "5.55", "type": "RegisteredResources"}
            },
            "layoutOptimization": "None",
            "resourcePackages": [pack, visual_3d(kit, root)],
            "objects": {"outspacePane": style(expanded=lit(False))},
        },
    )

    def words(box, value, size, c=INK, bold=False):
        v = visual("textbox", box, alt=value)
        run = {"fontSize": f"{size}pt", "color": c, "fontFamily": FONT} | ({"fontWeight": "bold"} if bold else {})
        v["visual"]["objects"] = {"general": style(paragraphs=[{"textRuns": [{"value": value, "textStyle": run}]}])}
        return v

    def card(v, title="", back=CARD, ink=INK):
        """A card with round corners."""
        o = v["visual"]["visualContainerObjects"]
        o["background"] = style(show=lit(True), color=colour(back), transparency=lit(0))
        o["border"] = style(show=lit(True), color=colour(back), radius=lit(10))
        o["dropShadow"] = style(show=lit(False))
        o["title"] = style(
            show=lit(bool(title)),
            text=text(title),
            fontSize=lit(13),
            bold=lit(True),
            fontColor=colour(ink),
            fontFamily=text(FONT),
        )
        o["padding"] = (
            style(top=lit(12), left=lit(16), right=lit(14), bottom=lit(8))
            if title
            else style(top=lit(0), left=lit(0), right=lit(0), bottom=lit(0))
        )
        return v

    def buttons(box, column, columns, rows, alt, one=False, start=None):
        """start: the value chosen when the page opens, the same one the 3D scene shows without a choice."""
        t, c = column.split(".")
        first = {"filter": {"Version": 2, "From": [{"Name": "s", "Entity": t, "Type": 0}], "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": c}}], "Values": [[{"Literal": {"Value": f"'{start}'"}}]]}}}]}}  # fmt: skip
        return visual(
            "advancedSlicerVisual",
            box,
            roles={"Values": [column]},
            objects={
                "layout": style(columnCount=lit(f"{columns}L"), rowCount=lit(f"{rows}L"), cellPadding=lit("5L")),
                "selection": style(singleSelect=lit(one), strictSingleSelect=lit(False)),
                "shapeCustomRectangle": [
                    state("default", tileShape=text("rectangleRoundedByPixel"), rectangleRoundedCurve=lit("8L"))
                ],
                "label": [state("default", show=lit(False))],
                "value": [
                    state(
                        "default",
                        fontSize=lit(11),
                        fontColor=colour("#FFFFFF"),
                        fontFamily=text(FONT),
                        horizontalAlignment=text("center"),
                    ),
                    state("selection:selected", fontColor=colour(CHARCOAL)),
                    state("interaction:hover", fontColor=colour("#FFFFFF")),
                ],
                "fillCustom": [
                    state("default", show=lit(True), fillColor=colour(CHARCOAL), transparency=lit(0)),
                    state("selection:selected", fillColor=colour(GOLD), transparency=lit(0)),
                    state("interaction:hover", fillColor=colour("#3C3741"), transparency=lit(0)),
                ],
                "outline": [state("default", show=lit(False))],
                **({"general": style(filter=first)} if start else {}),
            },
            alt=alt,
            clear=True,
        )

    axis = dict(showAxisTitle=lit(False), labelColor=colour(SOFT), fontSize=lit(11), fontFamily=text(FONT))
    rail = visual(
        "shape",
        (0, 0, 200, 720),
        objects={
            "shape": style(tileShape=text("rectangle")),
            "fill": [
                {"properties": {"show": lit(True)}},
                state("default", fillColor=colour(RAIL), transparency=lit(0)),
            ],
            "outline": style(show=lit(False)),
        },
        alt="Filter area",
        clear=True,
    )
    nav = visual(
        "pageNavigator",
        (16, 56, 168, 232),
        objects={
            "layout": style(orientation=lit(1), cellPadding=lit(2)),
            "shape": style(tileShape=text("rectangleRounded")),
            "text": [
                state(s, fontSize=lit(12), fontColor=colour(c), fontFamily=text(FONT))
                for s, c in (("default", "#FFFFFF"), ("selected", CHARCOAL))
            ],
            "fill": [
                state(s, show=lit(True), fillColor=colour(c), transparency=lit(0))
                for s, c in (("default", RAIL), ("selected", GOLD), ("hover", CHARCOAL))
            ],
            "outline": [
                state(s, show=lit(False), lineColor=colour(RAIL), weight=lit(0))
                for s in ("default", "selected", "hover")
            ],
        },
        alt="Pages",
    )
    reset = visual(
        "actionButton",
        (16, 674, 168, 34),
        objects={
            "icon": style(show=lit(False)),
            "text": [
                {"properties": {"show": lit(True)}},
                state(
                    "default",
                    text=text("Clear all filters"),
                    fontColor=colour("#FFFFFF"),
                    fontSize=lit(11),
                    fontFamily=text(FONT),
                ),
            ],
            "fill": [{"properties": {"show": lit(False)}}],
            "outline": [
                {"properties": {"show": lit(True)}},
                state("default", lineColor=colour(PURPLE), weight=lit(1), roundEdge=lit(8)),
            ],
        },
        alt="Clear all filters",
        clear=True,
    )
    reset["visual"]["visualContainerObjects"]["visualLink"] = style(show=lit(True), type=text("ClearAllSlicers"))

    def scene(name, rows, alt, pick=(), names=None):
        """The 3D stage: the whole page right of the filters. Charts and numbers stand on top of it."""
        v = visual(GUID, (200, 0, 1080, 720), roles={"rows": rows} | ({"pick": list(pick)} if pick else {}), names=names, alt=alt, clear=True)  # fmt: skip
        v["visual"]["objects"] = {"scene": style(page=text(name), ground=text(GROUND))}
        return v

    TOP, LOW, TALL = (836, 106, 424, 290), (836, 406, 424, 294), (836, 106, 424, 594)

    def chart(kind, box, title, roles, objects=None, colours=(), names=None, sort=None, dark=False):
        """colours: one for each measure, or (column, value, colour)."""
        dots = [
            {"properties": {"fill": colour(c[-1])}, "selector": {"metadata": c[0]}}
            if len(c) == 2
            else kit.point(c[0], c[1], c[2])
            for c in colours
        ]
        base = {
            "categoryAxis": style(**axis, gridlineShow=lit(False)),
            "valueAxis": style(**axis, gridlineShow=lit(True), gridlineColor=colour(LINE)),
            "legend": style(show=lit(len(colours) > 1), position=text("Top"), labelColor=colour(INK), fontSize=lit(11), showTitle=lit(False), fontFamily=text(FONT)),
            "dataPoint": dots,
            "labels": style(show=lit(True), fontSize=lit(11), color=colour(CHARCOAL if dark else INK), fontFamily=text(FONT)),
        }  # fmt: skip
        return card(visual(kind, box, roles=roles, objects=base | (objects or {}), names=names, sort=sort), title)

    def coloured(v, value, back, ink, pad=6):
        """A table without lines whose cells take their colour from a measure."""

        def by(m):
            return {"solid": {"color": {"expr": kit.field(m)["field"]}}}

        plain = dict(fontFamily=text(FONT), fontColor=colour(INK), backColor=colour(CARD))
        lines = {f"grid{k}{w}": x for k in ("Vertical", "Horizontal") for w, x in (("", lit(True)), ("Color", colour(CARD)), ("Weight", lit(3)))}  # fmt: skip
        v["visual"]["objects"] = {
            "columnFormatting": [{"properties": {"alignment": text("Center")}, "selector": {"metadata": value}}],
            "grid": style(**lines, outlineColor=colour(CARD), rowPadding=lit(pad), textSize=lit(12)),
            "rowHeaders": style(**plain),
            "columnHeaders": style(**plain, alignment=text("Center"), showExpandCollapseButtons=lit(True), autoSizeColumnWidth=lit(True), columnAdjustment=text("growToFit")),
            "subTotals": style(rowSubtotals=lit(False), columnSubtotals=lit(False)),
            "values": [
                {"properties": dict(fontFamily=text(FONT), fontColorPrimary=colour(INK), fontColorSecondary=colour(INK), backColorPrimary=colour(CARD), backColorSecondary=colour(CARD))},
                {"properties": {"backColor": by(back), "fontColor": by(ink)}, "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": value}},
            ],
        }  # fmt: skip
        return v

    def page(title, says, cards, filters, stage, *large):
        """The frame of every page. filters: heading, then the visual that filters; cards and the finding are measures."""
        finding = picture((232, 56, 1026, 32), says, "The finding in one sentence")
        finding["visual"]["visualContainerObjects"]["padding"] = style(top=lit(0), left=lit(0), right=lit(0), bottom=lit(0))  # fmt: skip
        out, y = [], 298
        for name, v in filters:
            v["position"].update(x=16, y=y + 34, width=168)
            head = card(words((10, y, 180, 30), name, 11, GOLD, True), back=CARD)
            head["visual"]["visualContainerObjects"]["padding"] = style(
                top=lit(2), left=lit(8), right=lit(4), bottom=lit(0)
            )
            out += [head, v]
            y += 38 + v["position"]["height"]
        assert y <= 674, title
        keys = [card(picture((224 + 198 * i, 610, 188, 92), m, f"Key number: {m}")) for i, m in enumerate(cards)]
        name = words((10, 10, 184, 44), "NOxPrint", 21, GOLD, True)
        box = visual("shape", (212, 8, 1056, 88), objects={"shape": style(tileShape=text("rectangleRounded"), roundEdge=lit(12)), "fill": [{"properties": {"show": lit(True)}}, state("default", fillColor=colour(BOX), transparency=lit(0))], "outline": [state("default", show=lit(True), lineColor=colour(PURPLE), weight=lit(1), roundEdge=lit(12))]}, alt="Title box", clear=True)  # fmt: skip
        bar = visual("shape", (212, 22, 5, 60), objects={"shape": style(tileShape=text("rectangle")), "fill": [{"properties": {"show": lit(True)}}, state("default", fillColor=colour(GOLD), transparency=lit(0))], "outline": style(show=lit(False))}, alt="Gold mark", clear=True)  # fmt: skip
        return [stage, copy.deepcopy(rail), name, copy.deepcopy(nav), *out, copy.deepcopy(reset), box, bar, words((226, 8, 1030, 52), title, 24, INK, True), finding, *keys, *large]  # fmt: skip

    def high(h):
        return (16, 0, 168, h)

    def of(t, *names):
        return [f"{t}.[Card {n}]" for n in names]

    # ---- 1 ship engine
    def point(n, c):
        return {"properties": {"fill": colour(c)}, "selector": {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0, "Left": kit.field("cylinders.no")["field"], "Right": {"Literal": {"Value": f"{n}L"}}}}}]}}  # fmt: skip

    shades = [(1, HOT), (2, GOLD), (3, LILAC), (4, COLD), (5, GREY), (6, GOOD)]
    line = chart(
        "lineChart", TOP, "Month by month, \u00b0C against the other five", {"Category": ["months.month"], "Y": ["ship_log.[Gap]"], "Series": ["cylinders.no"]},
        {
            "categoryAxis": style(**axis, axisType=text("Scalar"), gridlineShow=lit(False)), "legend": style(show=lit(True), position=text("Top"), labelColor=colour(INK), fontSize=lit(11), showTitle=lit(True), titleText=text("Cylinder"), fontFamily=text(FONT)),
            "lineStyles": style(strokeWidth=lit(3), showMarker=lit(False)), "dataPoint": [point(n, c) for n, c in shades], "labels": style(show=lit(False)),
        },
        sort=("months.month", "Ascending"),
    )  # fmt: skip
    heat = visual(
        "pivotTable", LOW, roles={"Rows": ["cylinders.cylinder"], "Columns": ["months.year", "ship_log.speed"], "Values": ["ship_log.[Gap]"]},
        names={"cylinders.cylinder": " ", "months.year": "Year", "ship_log.speed": "Engine speed, rpm"},
    )  # fmt: skip
    heat = coloured(
        card(heat, "Year by year. Open a year to see the speed"),
        "ship_log.Gap",
        "ship_log.[Gap back]",
        "ship_log.[Gap ink]",
        6,
    )
    for k in ("Columns", "Rows"):
        heat["visual"]["query"]["queryState"][k]["projections"][0]["active"] = True
    ship = page(
        "Ship engine: which cylinder drifts away?", "ship_log.[Finding]", of("ship_log", "rounds", "widest", "far"),
        [("Year", buttons(high(92), "months.year", 2, 2, "Year")), ("Engine speed, rpm", buttons(high(146), "ship_log.speed", 1, 3, "Engine speed"))],
        scene("Ship", ["cylinders.no", "ship_log.[Gap]"], "3D ship engine with running pistons, valves and camshaft. A click on a cylinder filters the page"), line, heat,
    )  # fmt: skip

    # ---- 2 injector
    kinds = [("injector.state", "Normal", GREY), ("injector.state", "One hole", GOLD), ("injector.state", "Other fault", "#6E6A73"), ("injector.state", "Two holes", HOT)]  # fmt: skip
    bars = chart(
        "clusteredColumnChart", TOP, "Peak pressure against usual, %", {"Category": ["injector.cylinder"], "Y": ["injector.[Peak pressure change]"], "Series": ["injector.state"]},
        {"valueAxis": style(show=lit(False), gridlineShow=lit(False))}, kinds,
    )  # fmt: skip
    trio = [("injector.cylinder", f"Cylinder {n}", c) for n, c in ((1, COLD), (2, GOOD), (3, HOT))]
    minutes = chart(
        "lineChart", LOW, "Minute by minute, % against usual", {"Category": ["injector.minute"], "Y": ["injector.[Shown change]"], "Series": ["injector.cylinder"]},
        {"categoryAxis": style(**axis, axisType=text("Scalar"), gridlineShow=lit(False)), "lineStyles": style(strokeWidth=lit(3), showMarker=lit(False)), "labels": style(show=lit(False))}, trio, sort=("injector.minute", "Ascending"),
    )  # fmt: skip
    injector = page(
        "Injector: can one blocked hole be seen?", "injector.[Finding injector]", of("injector", "pressure", "steps", "others"),
        [("Injector of cylinder 3", buttons(high(178), "injector.kind", 1, 4, "State of the injector", True, "Two holes blocked")), ("Engine load, Nm", buttons(high(92), "injector.load", 2, 2, "Engine load in Nm"))],
        scene("Injector", ["injector.[Pressure]"], "3D injector cut open, with needle, spring, coil and spray", ["injector.[Chosen kind]"]), bars, minutes,
    )  # fmt: skip

    # ---- 3 exhaust cleaning
    seven = chart(
        "clusteredBarChart", (836, 106, 424, 366), "Alarms in 100 checks, simulated faults", {"Category": ["detection.problem"], "Y": ["detection.[By NOxPrint]", "detection.[By the limit]"]},
        {"valueAxis": style(show=lit(False), gridlineShow=lit(False)), "categoryAxis": style(**axis, gridlineShow=lit(False), innerPadding=lit(18), maxMarginFactor=lit(45))}, [("detection.By NOxPrint", GOLD), ("detection.By the limit", LILAC)],
        {"detection.[By NOxPrint]": "NOxPrint", "detection.[By the limit]": "Fixed limit"}, ("detection.problem", "Ascending"),
    )  # fmt: skip
    levels = chart(
        "columnChart", (836, 482, 424, 218), "Real truck engines by NOx, g per kg CO2", {"Category": ["engines.nox_level"], "Y": ["engines.[Engines]"], "Series": ["engines.nox_result"]},
        {"valueAxis": style(show=lit(False), gridlineShow=lit(False)), "categoryAxis": style(**(axis | dict(fontSize=lit(10))), gridlineShow=lit(False), innerPadding=lit(12))}, [("engines.nox_result", "Under limit", GREY), ("engines.nox_result", "Above limit", HOT), ("engines.nox_result", "Not measured", "#55505A")], sort=("engines.nox_level", "Ascending"),
    )  # fmt: skip
    exhaust = page(
        "Exhaust cleaning: who notices a weak catalyst?", "detection.[Finding NOx]", of("detection", "NOxPrint", "own normal", "fixed limit"),
        [("What goes wrong", buttons(high(330), "detection.problem", 1, 7, "What goes wrong", True, "Catalyst \u22125 points"))],
        scene("Exhaust", ["detection.[Chosen problem]"], "3D exhaust cleaning of a truck, cut open, with NOx balls", ["detection.[Chosen problem]"]), seven, levels,
    )  # fmt: skip

    # ---- 4 faults
    result = chart(
        "barChart", TOP, "Every run with damage: found and named?", {"Category": ["bench.fault"], "Y": ["bench.[Right name]", "bench.[Wrong name]", "bench.[Missed]"]},
        {"valueAxis": style(show=lit(False), gridlineShow=lit(False)), "categoryAxis": style(**axis, gridlineShow=lit(False), maxMarginFactor=lit(45))}, [("bench.Right name", GOOD), ("bench.Wrong name", LILAC), ("bench.Missed", HOT)],
        {"bench.[Right name]": "Right part", "bench.[Wrong name]": "Wrong part", "bench.[Missed]": "Missed"},
        dark=True,
    )  # fmt: skip
    speed = visual("pivotTable", LOW, roles={"Rows": ["bench.fault"], "Columns": ["bench.load"], "Values": ["bench.[Run result]"]}, names={"bench.fault": " ", "bench.load": "Engine load"})  # fmt: skip
    speed = coloured(
        card(speed, "Minutes until the alarm, by engine load"),
        "bench.Run result",
        "bench.[Run back]",
        "bench.[Run ink]",
        11,
    )
    faults = page(
        "Faults: is real engine damage found?", "bench.[Finding faults]", of("bench", "found", "named", "normal"),
        [("Damaged part", buttons(high(184), "bench.fault", 1, 4, "Damaged part")), ("Engine load", buttons(high(92), "bench.load", 2, 2, "Engine load"))],
        scene("Faults", ["bench.fault", "bench.[Fault alarms]", "bench.[Fault runs]"], "3D turbocharger, cooler, pump and filter, cut open", names={"bench.[Fault alarms]": "Found", "bench.[Fault runs]": "Runs"}), result, speed,
    )  # fmt: skip

    # ---- 5 workshop
    start = {
        "filter": {
            "Version": 2,
            "From": [{"Name": "s", "Entity": "shares", "Type": 0}],
            "Where": [{"Condition": {"Comparison": {"ComparisonKind": 0, "Left": {"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": "share"}}, "Right": {"Literal": {"Value": "5D"}}}}}],
        }
    }  # fmt: skip
    slider = visual(
        "slicer", high(70), roles={"Values": ["shares.share"]}, alt="Share of trucks to check", clear=True,
        objects={
            "data": style(mode=text("Single"), numericStart=lit(5.0)), "general": style(filter=start), "header": style(show=lit(False)), "slider": style(show=lit(True), color=colour(GOLD)),
            "numericInputStyle": style(fontColor=colour(INK), textSize=lit(14), fontFamily=text(FONT), background=colour(CHARCOAL)),
        },
    )  # fmt: skip
    curve = chart(
        "lineChart", TOP, "Repairs found, by share of trucks checked", {"Category": ["gain.checked_pct"], "Y": ["trucks.[With the score]", "trucks.[By chance]", "trucks.[Your choice]"]},
        {
            "categoryAxis": style(**axis, axisType=text("Scalar"), gridlineShow=lit(False)), "labels": style(show=lit(False)),
            "lineStyles": [{"properties": {"strokeWidth": lit(3), "showMarker": lit(False)}}, {"properties": {"showMarker": lit(True), "markerSize": lit(13)}, "selector": {"metadata": "trucks.Your choice"}}],
        },
        [("trucks.With the score", GOLD), ("trucks.By chance", GREY), ("trucks.Your choice", "#FFFFFF")],
        {"trucks.[With the score]": "With my score", "trucks.[By chance]": "By chance", "trucks.[Your choice]": "Your choice"},
    )  # fmt: skip
    rate = visual("pivotTable", LOW, roles={"Rows": ["trucks.service"], "Columns": ["trucks.truck_type"], "Values": ["trucks.[Rate]"]}, names={"trucks.service": " ", "trucks.truck_type": "Truck type"})  # fmt: skip
    rate = coloured(
        card(rate, "Share that needed the repair, by time in service"),
        "trucks.Rate",
        "trucks.[Rate back]",
        "trucks.[Rate ink]",
        11,
    )
    workshop = page(
        "Workshop: which of 5,045 trucks first?", "trucks.[Finding trucks]", of("trucks", "checked", "repairs", "chance"),
        [("Trucks to check, %", slider), ("Time in service, steps", buttons(high(190), "trucks.service", 1, 4, "Time in service"))],
        scene("Workshop", ["trucks.hundredth", "trucks.[Repairs]", "trucks.[Picked]"], "3D queue of 100 trucks in front of the workshop gate", ["trucks.[Share picked]"]), curve, rate,
    )  # fmt: skip

    # ---- 6 mtu engines
    tiers = [("mtu.tier", "Tier 2", HOT), ("mtu.tier", "Tier 3", GOLD), ("mtu.tier", "Interim Tier 4", LILAC), ("mtu.tier", "Tier 4", GOOD)]  # fmt: skip
    tests = chart(
        "barChart", TALL, "All 18 type tests, g NOx per kg of CO2", {"Category": ["mtu.test"], "Y": ["mtu.[Level]"], "Series": ["mtu.tier"]},
        {"valueAxis": style(show=lit(False), gridlineShow=lit(False)), "categoryAxis": style(**axis, gridlineShow=lit(False), innerPadding=lit(25), maxMarginFactor=lit(45)), "labels": style(show=lit(True), fontSize=lit(11), color=colour(CHARCOAL), fontFamily=text(FONT), labelOverflow=lit(True))}, tiers, sort=("mtu.[Level]", "Ascending"),
    )  # fmt: skip
    mtu = page(
        "mtu engines: what is normal for them?", "mtu.[Finding mtu]", of("mtu", "tests", "lowest", "above"),
        [("Engine series", buttons(high(92), "mtu.series", 2, 2, "Engine series")), ("Emission rule", buttons(high(184), "mtu.tier", 1, 4, "Emission rule"))],
        scene("mtu", ["mtu.model", "mtu.tier", "mtu.g_per_kg"], "3D engine that builds itself with the number of cylinders of the chosen type"), tests,
    )  # fmt: skip

    # ---- 7 SQL
    which = buttons((224, 424, 184, 284), "asks.page", 1, 8, "Page whose SQL is shown", True, "Engine queue")
    answer = card(
        picture((418, 410, 842, 290), "asks.[Answer]", "The SQL of the chosen page and its answer"), back=CHARCOAL
    )
    sql = page(
        "SQL: from raw files to this report", "sql_steps.[Finding SQL]", [],
        [("Data set", buttons(high(330), "sql_steps.data", 1, 7, "Data set", True))],
        scene("SQL", ["sql_steps.data", "sql_steps.rows_in", "sql_steps.rows_out", "sql_steps.rows_less", "sql_steps.what"], "3D machine: rows fall in, bad rows are dropped, clean rows become views"),
        words((218, 388, 196, 34), "The query behind", 13, GOLD, True), which, answer,
    )  # fmt: skip

    # ---- 8 proof
    failed = card(picture(TALL, "rules.[Failed list]", "The rules that failed, with their results"))
    proof = page(
        "Proof: what worked and what did not?", "rules.[Finding proof]", of("rules", "passed", "failed", "locked"),
        [("My tests were about", buttons(high(146), "rules.about", 1, 3, "My tests were about"))],
        scene("Proof", ["rules.rule", "rules.about", "rules.passed", "rules.what", "rules.result"], "One piston for each of 29 rules. The failed ones stand still"), failed,
    )  # fmt: skip

    pages = {"Ship engine": ship, "Injector": injector, "Exhaust": exhaust, "Faults": faults, "Workshop": workshop, "mtu engines": mtu, "SQL": sql, "Proof": proof}  # fmt: skip
    whole = [seven, bars]  # these charts show every value, also when a button is chosen
    panel = {  # what the Filters panel on the right offers on each page, beside the buttons
        "Ship engine": {"months.year": "Year", "ship_log.speed": "Engine speed, rpm", "cylinders.cylinder": "Cylinder", "months.month": "Month"},
        "Injector": {"injector.kind": "State of the injector", "injector.load": "Engine load, Nm", "injector.cylinder": "Cylinder", "injector.run": "Test run"},
        "Exhaust": {"detection.problem": "What goes wrong", "detection.method": "Method", "engines.nox_result": "Truck engine NOx", "engines.test_group": "Group of truck engines"},
        "Faults": {"bench.fault": "Damaged part", "bench.load": "Engine load", "bench.run": "Test run"},
        "Workshop": {"trucks.service": "Time in service, steps", "trucks.truck_type": "Truck type"},
        "mtu engines": {"mtu.series": "Engine series", "mtu.tier": "Emission rule", "mtu.model": "Engine model"},
        "SQL": {"sql_steps.data": "Data set", "sql_steps.what": "What the cleaning did", "asks.page": "Query of the page"},
        "Proof": {"rules.about": "My tests were about", "rules.rule": "Rule", "rules.result": "Result"},
    }  # fmt: skip
    for title, items in pages.items():
        n = re.sub(r"\W", "_", title.lower())
        filters = [v for v in items if v["visual"]["visualType"] in ("advancedSlicerVisual", "slicer")]
        back = style(color=colour(GROUND), transparency=lit(0))

        def away(a, b):
            return (a not in filters and b in filters) or (a in filters and b in whole and a["position"]["y"] < 400)  # fmt: skip

        dump(
            d / f"pages/{n}/page.json",
            {
                "$schema": kit.SCHEMA + "page/1.0.0/schema.json",
                "name": n,
                "displayName": title,
                "displayOption": "FitToPage",
                "height": 720,
                "width": 1280,
                "objects": {"background": back, "outspace": back},
                "filterConfig": {"filters": [kit.panel_filter(f"{n}_{c}", c, w) for c, w in panel[title].items()]},
                # a click in a chart leaves the filter buttons as they are
                "visualInteractions": [
                    {"source": f"{n}_{i}", "target": f"{n}_{j}", "type": "NoFilter"}
                    for i, a in enumerate(items)
                    for j, b in enumerate(items)
                    if i != j and "query" in a["visual"] and away(a, b)
                ],
            },
        )
        for i, v in enumerate(items):
            v["position"].update(z=i * 1000, tabOrder=i * 1000)
            o = v["visual"]["visualContainerObjects"]
            o["general"][0]["properties"]["keepLayerOrder"] = lit(True)  # a click brings nothing to the front
            if v is not heat and v is not line:  # these two keep the buttons to open a year or a month
                o["visualHeader"] = style(show=lit(False))
            dump(
                d / f"pages/{n}/visuals/{n}_{i}/visual.json",
                {"$schema": kit.SCHEMA + "visualContainer/1.0.0/schema.json", "name": f"{n}_{i}", **v},
            )
    names = [re.sub(r"\W", "_", t.lower()) for t in pages]
    dump(
        d / "pages/pages.json",
        {"$schema": kit.SCHEMA + "pagesMetadata/1.0.0/schema.json", "pageOrder": names, "activePageName": names[0]},
    )

    from presentation import skin
    skin(root)
