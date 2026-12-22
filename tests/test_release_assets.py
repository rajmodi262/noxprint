"""Local consistency checks for the offline dashboard, guide and workbook."""

import csv
import json
import re
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
BI = ROOT / "powerbi"


def test_powerbi_table_bindings_have_local_data():
    sources = set()
    for path in (BI / "NOxPrint.SemanticModel/definition/tables").glob("*.tmdl"):
        definition = path.read_text("utf-8-sig")
        for name in re.findall(r'Folder & "([^"]+\.csv)"', definition):
            with (BI / "data" / name).open(encoding="utf-8-sig", newline="") as stream:
                rows = csv.reader(stream)
                headers = next(rows)
                assert len(set(headers)) == len(headers)
                assert all(len(r) == len(headers) for r in rows), name
                for column in re.findall(r"sourceColumn: (.+)", definition):
                    assert column.strip().strip("'") in headers, (name, column)
            sources.add(name)
    assert sources == {path.name for path in (BI / "data").glob("*.csv")}


def test_powerbi_pages_and_visuals_are_present():
    projects = list(BI.glob("*.pbip"))
    assert len(projects) == 2
    for path in projects:
        report = BI / json.loads(path.read_text("utf-8-sig"))["artifacts"][0]["report"]["path"]
        pages = report / "definition/pages"
        order = json.loads((pages / "pages.json").read_text("utf-8-sig"))["pageOrder"]
        assert order and len(order) == len(set(order))
        for page in order:
            definition = json.loads((pages / page / "page.json").read_text("utf-8-sig"))
            assert definition["name"] == page
            visuals = list((pages / page).glob("visuals/*/visual.json"))
            assert visuals
            for visual in visuals:
                assert json.loads(visual.read_text("utf-8-sig"))["name"] == visual.parent.name


def test_downtime_scenario_inputs_and_calculation_chain():
    book = load_workbook(ROOT / "business/Downtime calculator.xlsx")
    sheet = book.worksheets[0]
    assert sheet["B15"].value == "=B14*B5"
    assert sheet["B18"].value == "=B16-B17"
    assert sheet["B19"].value == "=B18/B4"
    assert all(sheet[f"B{n}"].data_type == "f" for n in range(13, 21))
    assert len(sheet.data_validations.dataValidation) >= 3
    for tab in book:
        for row in tab:
            for cell in row:
                if cell.data_type == "f":
                    assert "#REF!" not in cell.value
    book.close()


class Links(HTMLParser):
    def handle_starttag(self, tag, attrs):
        for field, value in attrs:
            if field in ("href", "src", "poster"):
                url = urlsplit(value)
                if not url.scheme and url.path:
                    assert (ROOT / "docs" / unquote(url.path)).is_file(), value


def test_operator_guide_offline_links():
    Links().feed((ROOT / "docs/START-HERE.html").read_text("utf8"))
