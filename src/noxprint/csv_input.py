"""Turn a person's own CSV file into the same table the EPA loader makes, or say exactly what is wrong with it."""

import io
import re
from pathlib import Path

import numpy as np
import pandas as pd

MAX_MB, MAX_HOURS = 100, 48
COLD_BELOW_C = 250.0  # stands in for EPA's cold-catalyst column; see experiments/csv_assumptions.py


def same(v):
    return v


# key: (label, {unit: conversion}, words that suggest the column, lowest and highest believable value)
FIELDS = {
    "time_s": (
        "Time",
        {"seconds, or date and time": same, "milliseconds": lambda v: v / 1000, "minutes": lambda v: v * 60},
        r"time|second|\bsec\b|stamp",
        None,
    ),
    "nox_ppm": ("NOx after the catalyst", {"ppm": same}, r"nox(?!.*(g/s|g_s|gs|mass|gram))", (-50, 5000)),
    "co2_pct": (
        "CO2 concentration",
        {"%": same, "ppm": lambda v: v / 1e4, "fraction (0 to 1)": lambda v: v * 100},
        r"co2.*(%|pct|perc|conc|ppm|vol)",
        (-1, 20),
    ),
    "co2_gs": ("CO2 mass flow", {"g/s": same, "kg/h": lambda v: v / 3.6}, r"co2.*(g/s|g_s|gs|mass|kg|flow)", (-1, 200)),
    "exhaust_c": (
        "Exhaust temperature",
        {"°C": same, "°F": lambda v: (v - 32) / 1.8, "K": lambda v: v - 273.15},
        r"exh|scr.*temp|egt|temp.*(out|cat)",
        (-50, 800),
    ),
}
UNIT_HINTS = {
    "milliseconds": r"\bms\b|_ms|milli",
    "minutes": r"\bmin",
    "ppm": "ppm",
    "fraction (0 to 1)": "frac",
    "kg/h": r"kg.?/?h",
    "°F": r"°f|_f\b|\(f\)|degf|fahr",
    "K": r"_k\b|\(k\)|kelvin",
}


class BadCsv(Exception):
    """The message is written for the person who chose the file."""


def read(path):
    """Every column as text, so nothing is guessed before the person has confirmed the columns."""
    raw = Path(path).read_bytes()
    if not raw.strip():
        raise BadCsv("This file is empty.")
    if len(raw) > MAX_MB * 1e6:
        raise BadCsv(f"This file is larger than {MAX_MB} MB. Save only the columns you need and try again.")
    if b"\0" in raw[:4096]:
        raise BadCsv("This is not a CSV text file. In Excel, use Save As and choose CSV UTF-8.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    sep = max(",;\t|", key=text.split("\n", 1)[0].count)
    try:
        table = pd.read_csv(io.StringIO(text), sep=sep, dtype=str, skipinitialspace=True, index_col=False)
    except (pd.errors.ParserError, pd.errors.EmptyDataError) as e:
        raise BadCsv(
            "The rows do not line up with the column names. Put the column names in the first row, with one reading per row below."
        ) from e
    table.columns = [str(c).strip() for c in table.columns]
    if len(table.columns) < len(FIELDS):
        raise BadCsv(
            f"This file has {len(table.columns)} column{'s' * (len(table.columns) != 1)}. NOxPrint needs five: time, NOx, CO2 concentration, CO2 mass flow and exhaust temperature."
        )
    if not len(table):
        raise BadCsv("This file has column names but no readings below them.")
    if sep != ",":  # German and French Excel write 103,5
        table = table.apply(
            lambda c: (
                c if c.str.contains(".", regex=False).any() else c.str.replace(r"^(-?\d*),(\d+)$", r"\1.\2", regex=True)
            )
        )
    if table.columns.duplicated().any():
        raise BadCsv(
            f"Two columns are called “{table.columns[table.columns.duplicated()][0]}”. Give every column its own name."
        )
    return table


def guess(names):
    """Best starting choice of (column, unit) for each field. The person can change it."""
    out, used = {}, set()
    for key, (_, units, words, _) in FIELDS.items():
        col = next((n for n in names if n not in used and re.search(words, n, re.I)), None)
        used.add(col)
        out[key] = (
            col,
            next(
                (u for u in units if u in UNIT_HINTS and re.search(UNIT_HINTS[u], (col or "").lower())),
                next(iter(units)),
            ),
        )
    return out


def to_seconds(text, change_unit, name):
    number = pd.to_numeric(text, errors="coerce")
    if number.notna().sum() >= max(1, text.notna().sum() / 2):
        t = change_unit(number)
    else:
        d = pd.to_datetime(text, errors="coerce", format="mixed")
        if d.notna().sum() < max(1, text.notna().sum() / 2):
            raise BadCsv(f"“{name}” does not look like a time. Choose the column with seconds or with a date and time.")
        t = (d - d.dropna().iloc[0]).dt.total_seconds().dropna()
        t = t + 86400 * (t.diff() < -43200).cumsum()  # the clock passed midnight
    return t.replace([np.inf, -np.inf], np.nan)


def convert(table, choice):
    """`choice` is {field: (column, unit)}. Returns one row per second; missing seconds stay missing."""
    missing = [FIELDS[k][0] for k in FIELDS if not choice.get(k, (None,))[0]]
    if missing:
        raise BadCsv("Choose a column for: " + ", ".join(missing) + ".")
    columns = [c for c, _ in choice.values()]
    twice = next((c for c in columns if columns.count(c) > 1), None)
    if twice:
        raise BadCsv(f"“{twice}” is chosen twice. Each measurement needs its own column.")
    out = {}
    for key, (col, unit) in choice.items():
        label, units, _, limits = FIELDS[key]
        text = table[col]
        if key == "time_s":
            out[key] = to_seconds(text, units[unit], col)
            continue
        v = pd.to_numeric(text, errors="coerce").replace([np.inf, -np.inf], np.nan)
        if v.notna().sum() < max(1, len(v) / 2):
            if text.isna().mean() >= 0.5:
                raise BadCsv(
                    f"“{col}” is empty in {100 * text.isna().mean():.0f}% of the rows. Check the sensor or the export."
                )
            example = next((str(x) for x, n in zip(text, v) if pd.notna(x) and pd.isna(n)), "empty cells")
            raise BadCsv(
                f"Most of “{col}” is not numbers (for example: {example[:30]}). Use a point for decimals and choose the right column."
            )
        v = units[unit](v.astype(float))
        low, high = limits
        outside = 1 - v.dropna().between(low, high).mean()
        if outside > 0.05:
            raise BadCsv(
                f"{label}: {100 * outside:.0f}% of “{col}” is outside {low} to {high} {next(iter(units))}. Check the column and its unit."
            )
        out[key] = v.where(v.between(low, high))
    from .intelligence import CHANNELS

    for key in CHANNELS:
        if key not in FIELDS and key in table and key not in columns:
            out[key] = pd.to_numeric(table[key],errors="coerce").replace([np.inf,-np.inf],np.nan)
    d = pd.DataFrame(out).dropna(subset=["time_s"])
    if len(d) < 2:
        raise BadCsv("No readings with a usable time were found.")
    if d.exhaust_c.median() > 450:
        raise BadCsv(
            "The exhaust temperature is above 450 °C for most of the trip. Check whether the unit should be °F or K."
        )
    if d.co2_pct.max() < 0.3:
        raise BadCsv("The CO2 concentration never reaches 0.3%. Check whether the unit should be a fraction.")
    step = d.time_s.diff().dropna()
    if (step < 0).any():
        raise BadCsv("The time goes backwards. Sort the rows by time, and use a file with only one trip.")
    if step.median() > 1.5:
        raise BadCsv(
            f"The file has one reading every {step.median():.0f} seconds. NOxPrint needs one reading every second."
        )
    d["time_s"] = np.floor(d.time_s - d.time_s.iloc[0] + 0.5)
    if d.time_s.iloc[-1] > MAX_HOURS * 3600:
        raise BadCsv(
            f"This file covers more than {MAX_HOURS} hours. Split it into single trips. If it is one trip, check the time unit."
        )
    d = d.groupby("time_s").mean()
    d = d.reindex(np.arange(d.index[-1] + 1)).rename_axis("time_s").reset_index()
    d["nox_gs"] = d.co2_gs * d.nox_ppm / (d.co2_pct.clip(lower=0.2) * 1e4) * 46 / 44
    d["cold"] = (d.exhaust_c < COLD_BELOW_C).astype(float)
    d["zero_check"] = d["regen"] = 0.0
    return d
