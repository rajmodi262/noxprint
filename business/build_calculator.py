"""Writes the downtime calculator as an Excel file with live formulas. Run: python business/build_calculator.py"""

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

# Idaho National Laboratory, INL/RPT-23-73954, tables 5 and 7 to 9: emergency diesel generators at US nuclear plants, 2013 to 2022
FAILURES, GENERATORS, YEARS, HOURS_OUT = 89 + 101 + 115, 242, 10, 33.9
RATE = FAILURES / (GENERATORS * YEARS)  # failures per generator per year


def value(generators, cost_per_hour, found_early, false_alarms, check_cost, rate=RATE, hours=HOURS_OUT):
    """The same sums as the workbook: cost of outages, saving, false alarm cost."""
    cost = generators * rate * hours * cost_per_hour
    return cost, cost * found_early, generators * false_alarms * check_cost


INPUTS = [
    ("Number of generators", 100, "EXAMPLE. Type your own."),
    (
        "Cost of one hour with one generator out of service",
        500,
        "EXAMPLE, any currency. For a standby generator this can be the price of a rented one.",
    ),
    (
        "Share of failures that monitoring prevents",
        0.3,
        "EXAMPLE. Not measured in this project. Only a field trial can give it.",
    ),
    ("False alarms per generator per year", 1, "EXAMPLE. Not measured in this project."),
    ("Cost of checking one false alarm", 200, "EXAMPLE, same currency."),
    (
        "Failures per generator per year",
        f"={FAILURES}/({GENERATORS}*{YEARS})",
        "US study: 305 failures, 242 generators, 10 years.",
    ),
    (
        "Hours out of service per failure",
        HOURS_OUT,
        "US study: average unplanned outage. Half of them are shorter than 14.7 hours.",
    ),
]
RESULTS = [
    ("Failures per year", "=B4*B9", "0.0"),
    ("Hours out of service per year", "=B13*B10", "#,##0"),
    ("Cost of those hours per year", "=B14*B5", "#,##0"),
    ("Saving from prevented failures", "=B15*B6", "#,##0"),
    ("Cost of false alarms", "=B4*B7*B8", "#,##0"),
    ("Left to pay for monitoring, per year", "=B16-B17", "#,##0"),
    ("Left to pay for monitoring, per generator per year", "=B18/B4", "#,##0"),
    ("Share that must be prevented to break even, before the monitoring bill", "=IF(B15=0,0,B17/B15)", "0%"),
]
# Part of the trucks checked, highest score first. Counted in experiments/fleet_scores.csv (5,045 trucks, 142 repairs).
SHARES = [0.02, 0.05, 0.1, 0.2, 1]


def fleet():
    """(part of the fleet, trucks to check, repairs found) for each share."""
    t = pd.read_csv(Path(__file__).parents[1] / "experiments/fleet_scores.csv").sort_values("place")
    return [(s, round(s * len(t)), int(t.repair.head(round(s * len(t))).sum())) for s in SHARES]


def fleet_sheet(w, bold, blue):
    """How much one repair found early must save before checking the trucks pays off."""
    s = w.create_sheet("Fleet break-even")
    s["A1"] = "When does checking the trucks with the highest scores pay off?"
    s["A1"].font = Font(bold=True, size=14)
    s["A3"], s["B3"], s["C3"] = "Cost of one check", 200, "EXAMPLE, any currency. Type your own."
    s["A4"], s["B4"], s["C4"] = "Saving when one repair is found early", 5000, "EXAMPLE. Not measured in this project."
    s["B3"].fill = s["B4"].fill = blue
    heads = ["Trucks checked", "Number", "Repairs found", "Checks per repair", "Saving needed per repair", "Result"]
    for c, head in enumerate(heads, 1):
        s.cell(6, c, head).font = bold
    for r, (share, trucks, repairs) in enumerate(fleet(), 7):
        for c, v in enumerate((share, trucks, repairs, f"=B{r}/C{r}", f"=D{r}*$B$3", f"=C{r}*$B$4-B{r}*$B$3"), 1):
            s.cell(r, c, v).number_format = ("0%", "#,##0", "0", "0.0", "#,##0", "#,##0")[c - 1]
    s["A13"] = "The last row is checking every truck, which needs no score."
    s["A14"] = "The trucks and repairs are real (Scania Component X, one unnamed part). The two costs are examples."
    s["A15"] = "It counts a repair as found early if the truck is in the checked group. Real use may find fewer."
    s.column_dimensions["A"].width = 40
    for c in "BCDEF":
        s.column_dimensions[c].width = 24


if __name__ == "__main__":
    w = Workbook()
    s = w.active
    s.title = "Downtime"
    bold, blue = Font(bold=True), PatternFill("solid", fgColor="DDEBF7")
    s["A1"] = "What does generator downtime cost, and what is monitoring worth?"
    s["A1"].font = Font(bold=True, size=14)
    s["A3"], s["B3"], s["C3"] = "Change the blue cells", "Value", "Where it comes from"
    for r, (name, v, source) in enumerate(INPUTS, 4):
        s.cell(r, 1, name)
        s.cell(r, 2, v)
        s.cell(r, 3, source)
        if r < 9:
            s.cell(r, 2).fill = blue
    s["B6"].number_format = "0%"
    s["B9"].number_format = "0.000"
    s["A12"], s["B12"] = "Result", "Value"
    for r, (name, f, style) in enumerate(RESULTS, 13):
        s.cell(r, 1, name)
        s.cell(r, 2, f).number_format = style
    for c in ("A3", "B3", "C3", "A12", "B12", "A18", "B18"):
        s[c].font = bold
    s["A22"] = (
        "The failure rate and the outage time come from large emergency generators at US nuclear plants. None of them is listed as mtu. Use your own rates when you have them."
    )
    s["A23"] = "Source: Idaho National Laboratory, INL/RPT-23-73954 (2023), https://www.osti.gov/biblio/2301185"
    s.column_dimensions["A"].width, s.column_dimensions["B"].width, s.column_dimensions["C"].width = 62, 14, 82
    share = DataValidation(
        type="decimal",
        operator="between",
        formula1="0",
        formula2="1",
        showErrorMessage=True,
        error="Type a share from 0% to 100%",
    )
    share.add("B6")
    s.add_data_validation(share)
    plus = DataValidation(
        type="decimal",
        operator="greaterThanOrEqual",
        formula1="0",
        showErrorMessage=True,
        error="Type a number, 0 or more",
    )
    [plus.add(c) for c in ("B5", "B7", "B8")]
    s.add_data_validation(plus)
    count = DataValidation(
        type="decimal", operator="greaterThanOrEqual", formula1="1", showErrorMessage=True, error="Type 1 or more"
    )
    count.add("B4")
    s.add_data_validation(count)
    fleet_sheet(w, bold, blue)
    w.save(Path(__file__).with_name("Downtime calculator.xlsx"))
    print([round(x) for x in value(100, 500, 0.3, 1, 200)], round(RATE, 3))
