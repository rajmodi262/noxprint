"""Check every recording in a folder and write one table, so nobody has to open the files one by one."""

import csv
import os
import re
import sys
import tempfile
from pathlib import Path

import pandas as pd

from . import analyse, csv_input

KINDS = (".csv", ".txt", ".xlsx", ".parquet")
COLUMNS = [
    "File",
    "Trip",
    "Result",
    "Pattern",
    "First alarm (h)",
    "Checks flagged (%)",
    "Last reading (times usual)",
    "Next half hour (times usual)",
    "NOx at 250 to 300 °C (g per kg CO2)",
    "Compared with other engines",
    "What to check",
    "Highest score (limit 0.94)",
    "Note",
]


def trips(path, mapping=None):
    """(trip name, table, note) for every trip in one file."""
    kind = path.suffix.lower()
    if kind == ".parquet":
        try:
            d = pd.read_parquet(path)
        except Exception as e:
            raise ValueError("This Parquet file is damaged.") from e
        if lost := {
            "time_s",
            "nox_ppm",
            "nox_gs",
            "co2_gs",
            "co2_pct",
            "exhaust_c",
            "cold",
            "regen",
            "zero_check",
        } - set(d.columns):
            raise ValueError(f"This Parquet file was not made by NOxPrint. Missing: {', '.join(sorted(lost))}.")
        yield path.stem, d, "Parquet with supplied mass and quality flags."
    elif kind == ".xlsx":
        from .loader import read_workbook

        for name, _, table, _ in read_workbook(path):
            yield name, table, "EPA workbook."
    else:
        table = csv_input.read(path)
        choice = mapping or csv_input.guess(list(table.columns))
        yield (
            path.stem,
            csv_input.convert(table, choice),
            "CSV estimates NOx mass and uses 250 C for cold operation. No zero-check or regeneration flags. "
            + ("Saved mapping: " if mapping else "Columns matched automatically: ")
            + ", ".join(f"{csv_input.FIELDS[k][0]} = {c} ({u})" for k, (c, u) in choice.items()),
        )


def fill_clock(table, note):
    """(table, note, True if the clock can be used). The note says how many seconds were missing."""
    try:
        full = analyse.fill_clock(table)
    except ValueError:
        return table, note, False
    blank = len(full) - len(table)
    return full, note + (f" The clock jumped: {blank} missing seconds were left blank." if blank else ""), True


def row(file, trip, r, note):
    if r["status"] == "short":
        return [
            file,
            trip,
            f"The {r['still'][0]} never changes" if r["still"] else "Not enough data",
            "",
            "",
            "",
            "",
            "",
            *peer(r),
            "",
            "",
            (note + " " if note else "")
            + r["why_short"]
            + ("" if r["still"] else f" {r['windows']} usable windows, {r['needed']} needed.")
            + silence(r),
        ]
    last, ahead, found = r["now_ratio"][-1] / max(r["normal_median"], 1e-6), r["outlook"], r["status"] == "pattern"
    also = f" It could also be {r['second']}." if found and r["second"] else ""
    return [
        file,
        trip,
        "Unusual pattern" if found else "No unusual pattern found",
        r["kind"] if found else "",
        round(r["first_h"], 2) if found else "",
        round(r["share"] * 100) if found else 0,
        round(float(last), 1),
        "" if ahead is None else f"{ahead[1]:.1f} (range {ahead[0]:.1f} to {ahead[2]:.1f})",
        *peer(r),
        r["advice"] if found else "",
        round(r["top"], 3),
        " ".join((note + silence(r) + " " + timing(r) + " " + r.get("doubt", "") + also + " " + aside(r)).split()),
    ]


def timing(r):
    spans = r["span_min"]
    span = f"{spans.min():.0f}-{spans.max():.0f}" if spans.min() != spans.max() else f"{spans[0]:.0f}"
    text = f"{len(spans)} checks of {span} min. {r['skipped_checks']} skipped for gaps."
    if r["status"] == "pattern":
        first = r["flagged"].argmax()
        text += f" First alert covers minutes {r['check_start_h'][first] * 60:.0f} to {r['first_h'] * 60:.0f}."
    return text


def peer(r):
    """NOx at one exhaust temperature, and whether other engines are lower."""
    return (
        ("", "") if r["peer"] is None else (round(r["peer"], 2), "High" if r["peer"] > analyse.PEER_LIMIT else "Usual")
    )


def aside(r):
    """What a reader should know beside the result: a lower level, or an engine unlike the training trucks."""
    text = []
    if r["status"] == "none" and r["lower"] < 0.5:
        text.append(
            f"NOx per CO2 fell to {r['lower']:.1f} times usual. A repair can do that, but so can an easier route: 14% of trips with no known change fall this far."
        )
    if r["outside"]:
        text.append(
            f"The {' and the '.join(r['outside'])} of this engine lies outside the trucks that NOxPrint learned from, so trust this result less."
        )
    return " ".join(text)


def silence(r):
    """A dead sensor leaves nothing to judge, so the result must say that readings stopped."""
    return (
        f" There is no NOx reading in the last {r['silent_h']:.1f} hours of the recording. Check the sensor and its wiring."
        if r["silent_h"] > 0.5
        else ""
    )


def safe(value):
    """A spreadsheet must not run a file name as a formula."""
    return "'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value


def by_number(path):
    """trip2 before trip10, as a person would sort."""
    return [(0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.split(r"(\d+)", path.name.lower()) if t]


def is_report(path):
    """Recognize previous exports even under custom file names or another locale."""
    if path.suffix.lower() != ".csv":
        return False
    try:
        with path.open(encoding="utf-8-sig", newline="") as f:
            header = f.readline(4096)
        return any(next(csv.reader([header], delimiter=sep)) == COLUMNS for sep in (",", ";"))
    except (OSError, UnicodeError, csv.Error):
        return False


def validate_output(source, path):
    if not path.parent.is_dir():
        raise ValueError("Choose an existing output folder.")
    if path.is_symlink() or (
        source.is_file() and (source.resolve() == path.resolve() or (path.exists() and source.samefile(path)))
    ):
        raise ValueError("Choose an output different from the input file.")
    if path.exists() and not is_report(path):
        raise ValueError("Choose a new CSV name. This file is not a NOxPrint report.")
    log_path = path.with_name("NOxPrint log.txt")
    if log_path.is_symlink() or (log_path.exists() and source.is_file() and source.samefile(log_path)):
        raise ValueError("The log path conflicts with an input. Choose another output folder.")
    if log_path.exists():
        with log_path.open("rb") as f:
            if f.readline(128).rstrip() != LOG_HEADER.strip().encode():
                raise ValueError("The log path contains another file. Choose another output folder.")


def recordings(folder):
    return sorted(
        (
            p
            for p in ([Path(folder)] if Path(folder).is_file() else Path(folder).iterdir())
            if p.is_file()
            and p.suffix.lower() in KINDS
            and not p.name.startswith(("~$", "NOxPrint results", "NOxPrint log"))
            and not is_report(p)
        ),
        key=by_number,
    )


def check_folder(folder, model, step=lambda done, total: True):
    """One row per trip. `step` is called before each file and may return False to stop. A file that cannot be read gets a row that says why, and the rest still run. One file is fine, too."""
    files = recordings(folder)
    rows = []
    for i, p in enumerate(files):
        if step(i, len(files)) is False:
            break
        try:
            for trip, d, note in trips(p):
                d, note, _ = fill_clock(d, note)
                rows.append(row(p.name, trip, analyse.analyse(d, model), note))
        except Exception as e:  # one damaged file must not stop the folder
            rows.append(
                [p.name, "", "Could not be read", "", "", "", "", "", "", "", "", "", str(e) or type(e).__name__]
            )
    return pd.DataFrame([[safe(v) for v in r] for r in rows], columns=COLUMNS)


def excel_style():
    """Excel splits columns at the list separator of Windows: a semicolon in Germany, with a comma in numbers."""
    if sys.platform != "win32":
        return {}
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as k:
        semicolon = winreg.QueryValueEx(k, "sList")[0] == ";"
    return {"sep": ";", "decimal": ","} if semicolon else {}


def save(table, path):
    """Publish a complete file, never truncate an existing source or a partial report."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, suffix=".tmp") as stream:
        tmp = Path(stream.name)
    try:
        table.to_csv(tmp, index=False, encoding="utf-8-sig", **excel_style())
        if path.is_symlink() or (path.exists() and not is_report(path)):
            raise ValueError("Refusing to replace a file that is not a NOxPrint report.")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


LOG_HEADER = "Time\tNOxPrint\tLimits\tFile\tTrip\tResult\tPattern\tHighest score\n"


def log(table, path, version):
    """One line per trip for a scheduled check, added to the end of the file."""
    from datetime import datetime

    new = not path.exists()
    with path.open("a", encoding="utf-8") as f:
        if new:
            f.write(LOG_HEADER)
        for r in table.itertuples(index=False):
            f.write(
                f"{datetime.now():%Y-%m-%d %H:%M:%S}\t{version}\t{analyse.LIMITS_MARK}\t{r[0]}\t{r[1]}\t{r[2]}\t{r[3]}\t{r[-2]}\n"
            )
