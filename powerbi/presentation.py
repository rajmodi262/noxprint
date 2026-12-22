"""Apply the presentation layout to the native report, keeping all scene bindings."""

from pathlib import Path
import json
import copy

HEADINGS = {
    "sql": ("How did the data reach Power BI?", "POSTGRESQL"),
    "workshop": ("Which trucks should the workshop inspect first?", "FLEET PLANNING"),
    "exhaust": ("Can we detect a loss in catalyst efficiency?", "SIMULATION"),
    "faults": ("Did the alarm identify the damaged part?", "BENCH TEST"),
    "injector": ("How does a blocked injector change pressure?", "BENCH TEST"),
    "ship_engine": ("Which cylinder departs from its peers?", "MARINE LOGS"),
    "mtu_engines": ("Does the truck reference fit mtu engines?", "TYPE TESTS"),
    "proof": ("Which tests did the model fail?", "VALIDATION"),
}
COLORS = {
    "#141216": "#08131D",
    "#0C0B0D": "#07121D",
    "#221F25": "#142938",
    "#1B181D": "#102231",
    "#2C2830": "#1B3345",
    "#3A363E": "#314653",
    "#4B4650": "#426073",
    "#BDB8C2": "#C2D5E1",
    "#8C8791": "#879EAE",
    "#D3D6DC": "#AECDE0",
    "#3FD1A8": "#56DBBF",
}


def skin(root):
    root = Path(root)
    pages = root / "definition/pages"

    def load(file):
        raw = file.read_text("utf-8-sig")
        for a, b in COLORS.items():
            raw = raw.replace(a, b)
        return json.loads(raw)

    def save(file, obj):
        file.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", "utf8", newline="\n")

    def run(v):
        return v["visual"]["objects"]["general"][0]["properties"]["paragraphs"][0]["textRuns"][0]

    def alt(v, txt):
        v["visual"]["visualContainerObjects"]["general"][0]["properties"]["altText"]["expr"]["Literal"]["Value"] = (
            "'" + txt + "'"
        )

    meta = load(pages / "pages.json")
    assert set(meta["pageOrder"]) == set(HEADINGS)
    meta.update(pageOrder=list(HEADINGS), activePageName="sql")
    save(pages / "pages.json", meta)
    theme = root / "StaticResources/RegisteredResources/theme.json"
    save(theme, load(theme))
    for ix, (name, (title, tag)) in enumerate(HEADINGS.items(), 1):
        sub = pages / name
        page = sub / "page.json"
        save(page, load(page))
        for f in sorted(sub.glob("visuals/*/visual.json")):
            j = load(f)
            v = j["visual"]
            po = j["position"]
            kind = v["visualType"]
            if kind == "textbox":
                r = run(j)
                if po["width"] >= 800:
                    po.update(width=802, y=9, height=49)
                    r["value"] = title
                    r["textStyle"]["fontSize"] = "23pt"
                    alt(j, title)
                    badge = copy.deepcopy(j)
                    badge["name"] = name + "_context"
                    badge["position"].update(x=1038, y=19, width=218, height=34, z=31000, tabOrder=31000)
                    lab = run(badge)
                    lab["value"] = f"{ix:02}  /  {tag}"
                    lab["textStyle"].update(color="#65DDCB", fontSize="12pt")
                    alt(badge, lab["value"])
                    folder = sub / "visuals" / badge["name"]
                    folder.mkdir(exist_ok=True)
                    save(folder / "visual.json", badge)
                elif r["value"] in ["The query behind", "Query & result", "SQL examples"]:
                    r["value"] = "SQL examples"
                    alt(j, "Select a query and read its stored result")
                elif r["value"] == "My tests were about":
                    r["value"] = "Test category"
                elif r["value"] == "What goes wrong":
                    r["value"] = "Fault scenario"
            if name == "sql" and j["name"] == "sql_13" and kind == "image":
                j["position"].update(x=502, width=758)
            if name == "sql" and kind == "advancedSlicerVisual" and "asks.page" in str(v["query"]):
                obj = v["objects"]
                layout = obj["layout"][0]["properties"]
                # Eight stacked tiles clip the captions in Power BI Desktop.
                j["position"].update(width=268)
                layout["columnCount"]["expr"]["Literal"]["Value"] = "2L"
                layout["rowCount"]["expr"]["Literal"]["Value"] = "4L"
                obj["value"][0]["properties"]["fontSize"]["expr"]["Literal"]["Value"] = "10D"
                layout["cellPadding"]["expr"]["Literal"]["Value"] = "3L"
                where = obj["general"][0]["properties"]["filter"]["filter"]["Where"][0]
                where["Condition"]["In"]["Values"] = [[{"Literal": {"Value": "'Engine queue'"}}]]
                alt(j, "PostgreSQL examples with saved results")
            if name == "sql" and kind == "advancedSlicerVisual" and "sql_steps.data" in str(v["query"]):
                obj = v["objects"]
                if "general" not in obj:
                    sample = load(sub / "visuals/sql_12/visual.json")
                    obj["general"] = sample["visual"]["objects"]["general"]
                    config = obj["general"][0]["properties"]["filter"]["filter"]
                    config["From"][0]["Entity"] = "sql_steps"
                    config["Where"][0]["Condition"]["In"]["Expressions"][0]["Column"]["Property"] = "data"
                if "general" in obj and "filter" in obj["general"][0]["properties"]:
                    where = obj["general"][0]["properties"]["filter"]["filter"]["Where"][0]
                    where["Condition"]["In"]["Values"] = [[{"Literal": {"Value": "'Truck engines'"}}]]
            if name == "sql" and kind == "image" and po["width"] == 842:
                alt(j, "Stored query and result. Use the SQL practice window to edit and execute queries.")
            if kind in (
                "shape",
                "textbox",
                "pageNavigator",
                "actionButton",
                "advancedSlicerVisual",
                "slicer",
                "image",
                "lineChart",
                "pivotTable",
                "clusteredBarChart",
                "columnChart",
                "clusteredColumnChart",
                "barChart",
            ):
                if json.loads(f.read_text("utf-8-sig")) != j:
                    save(f, j)


if __name__ == "__main__":
    skin(Path(__file__).parent / "NOxPrint dashboard.Report")
