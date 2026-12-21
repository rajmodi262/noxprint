"""Check every recording in a folder and write one table, so nobody has to open the files one by one."""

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


def trips(path):
    """(trip name, table, note) for every trip in one file."""
    kind = path.suffix.lower()
    if kind == ".parquet":
        try:
            d = pd.read_parquet(path)
        except Exception as e:
            raise ValueError("This Parquet file is damaged.") from e
        if lost := {"nox_ppm", "nox_gs", "co2_gs", "co2_pct", "exhaust_c", "cold", "regen", "zero_check"} - set(
            d.columns
        ):
            raise ValueError(f"This Parquet file was not made by NOxPrint. Missing: {', '.join(sorted(lost))}.")
        yield path.stem, d, ""
    elif kind == ".xlsx":
        from .loader import build_cache

        with tempfile.TemporaryDirectory() as out:
            build_cache(path, out)
            for p in sorted(Path(out).glob("*.parquet")):
                yield p.stem.split("__")[-1], pd.read_parquet(p), ""
    else:
        table = csv_input.read(path)
        choice = csv_input.guess(list(table.columns))
        yield (
            path.stem,
            csv_input.convert(table, choice),
            "Columns matched automatically: "
            + ", ".join(f"{csv_input.FIELDS[k][0]} = {c} ({u})" for k, (c, u) in choice.items()),
        )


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
            r["why_short"]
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
        " ".join((note + silence(r) + " " + r.get("doubt", "") + also + " " + aside(r)).split()),
    ]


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
    return "'" + value if isinstance(value, str) and value[:1] in "=+-@" and value else value


def by_number(path):
    """trip2 before trip10, as a person would sort."""
    return [(0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.split(r"(\d+)", path.name.lower()) if t]


def check_folder(folder, model, step=lambda done, total: True):
    """One row per trip. `step` is called before each file and may return False to stop. A file that cannot be read gets a row that says why, and the rest still run. One file is fine, too."""
    files = sorted(
        (
            p
            for p in ([Path(folder)] if Path(folder).is_file() else Path(folder).iterdir())
            if p.suffix.lower() in KINDS and not p.name.startswith(("~$", "NOxPrint results", "NOxPrint log"))
        ),
        key=by_number,
    )
    rows = []
    for i, p in enumerate(files):
        if step(i, len(files)) is False:
            break
        try:
            rows += [row(p.name, trip, analyse.analyse(d, model), note) for trip, d, note in trips(p)]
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
    # the mark at the start lets Excel show every letter correctly
    table.to_csv(path, index=False, encoding="utf-8-sig", **excel_style())


def log(table, path, version):
    """One line per trip for a scheduled check, added to the end of the file."""
    from datetime import datetime

    new = not path.exists()
    with path.open("a", encoding="utf-8") as f:
        if new:
            f.write("Time\tNOxPrint\tLimits\tFile\tTrip\tResult\tPattern\tHighest score\n")
        for r in table.itertuples(index=False):
            f.write(
                f"{datetime.now():%Y-%m-%d %H:%M:%S}\t{version}\t{analyse.LIMITS_MARK}\t{r[0]}\t{r[1]}\t{r[2]}\t{r[3]}\t{r[-2]}\n"
            )
