"""Read EPA heavy-duty in-use test workbooks into clean SI tables. Raw files are never changed."""

from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd
from python_calamine import CalamineWorkbook


def F_TO_C(v):
    return (v - 32) / 1.8


def SAME(v):
    return v


# source column (lower case) -> (our name, unit written in the file, conversion to SI)
NUMERIC = {
    "veh_speed": ("speed_kmh", "mph", lambda v: v * 1.609344),
    "ect": ("coolant_c", "deg. f", F_TO_C),
    "imt": ("intake_c", "deg. f", F_TO_C),
    "imp_abs": ("boost_bar", "bars", SAME),
    "temp_exh_at": ("exhaust_c", "deg. f", F_TO_C),
    "nox_conc": ("nox_ppm", "ppm", SAME),
    "co2_conc": ("co2_pct", "%", SAME),
    "nox_mass_sec_final": ("nox_gs", "g/s", SAME),
    "co2_mass_sec": ("co2_gs", "g/s", SAME),
    # The file says "hp/s" but describes the channel as engine calculated power, so it is read as hp.
    "hp_sec": ("power_kw", "hp/s", lambda v: v * 0.745699872),
}
FLAGS = {
    "zero_check_flag": "zero_check",
    "aftertreament_cold_ops_flag": "cold",  # spelling as in the EPA files
    "regen_signal": "regen",
    "ntez_flag": "nte_zone",
}


class BadFile(ValueError):
    """The file cannot be used. The message is written for the person using the tool."""


def clock_to_seconds(values):
    """hhmmss.s text (leading zeros may be missing) -> seconds, continuing past midnight."""
    v = pd.to_numeric(pd.Series(values), errors="coerce").to_numpy(float)
    sec = v // 10000 * 3600 + v // 100 % 100 * 60 + v % 100
    step = np.diff(sec, prepend=sec[:1])
    return sec + 86400 * np.cumsum(step < -43200)


def parse_data_sheet(rows, where="sheet"):
    """Rows of one '1 Hz' sheet -> table. Checks names and units before converting."""
    top = [[str(c).strip().lower() for c in r] for r in rows[:6]]
    h = next((i for i, r in enumerate(top) if "local_time" in r), None)  # the name row moves between test years
    u = next((i for i, r in enumerate(top) if "g/s" in r), None)
    if h is None or u is None:
        raise BadFile(f"{where}: column names or units were not found.")
    first = max(h, u, 2) + 1
    if len(rows) <= first:
        raise BadFile(f"{where}: no data rows.")
    head, units = top[h], top[u]
    missing = [c for c in ["local_time", *NUMERIC, *FLAGS] if c not in head]
    if missing:
        raise BadFile(f"{where}: missing columns: {', '.join(missing)}.")
    raw = pd.DataFrame(rows[first:], columns=range(len(head)))
    out = {"time_s": clock_to_seconds(raw[head.index("local_time")])}
    for name, (ours, unit, convert) in NUMERIC.items():
        i = head.index(name)
        if units[i] != unit:
            raise BadFile(f"{where}: {name} is in '{units[i]}', expected '{unit}'.")
        out[ours] = convert(pd.to_numeric(raw[i], errors="coerce"))
    for name, ours in FLAGS.items():
        out[ours] = raw[head.index(name)].astype(str).str.strip().str.upper().map({"Y": 1.0, "N": 0.0})
    d = pd.DataFrame(out)
    return d[d.time_s.notna()].reset_index(drop=True)


def listed_events(rows):
    """Start and stop clock times of the legal test events listed by the manufacturer."""
    for i, r in enumerate(rows):
        if "Event Sequence Number" in r:
            j = r.index("Event Sequence Number")
            ev = [(q[j + 1], q[j + 2]) for q in rows[i + 1 :] if str(q[j]).strip() and str(q[j + 1]).strip()]
            return [
                (float(a), float(b))
                for a, b in ev
                if re.fullmatch(r"[\d.]+", str(a)) and re.fullmatch(r"[\d.]+", str(b))
            ]
    return []


def runs(flag, minimum):
    """(start, stop) row numbers of every unbroken run of true values at least `minimum` long. O(n)."""
    f = np.r_[0, np.asarray(flag, bool).astype(int), 0]
    edge = np.flatnonzero(np.diff(f))
    return [(a, b) for a, b in zip(edge[::2], edge[1::2]) if b - a >= minimum]


def match_starts(found, listed, tolerance=2.0):
    """Number of listed start times with a found start within tolerance. Two pointers, O(a + b) after sorting."""
    found, listed = sorted(found), sorted(listed)
    i = hits = 0
    for t in listed:
        while i < len(found) and found[i] < t - tolerance:
            i += 1
        if i < len(found) and found[i] <= t + tolerance:
            hits += 1
            i += 1
    return hits


def read_workbook(path):
    """Yield (test name, truck name, table, listed events) for every test in one workbook."""
    path = Path(path)
    try:
        wb = CalamineWorkbook.from_path(str(path))
        names = wb.sheet_names
    except Exception as e:
        raise BadFile(f"{path.name} is damaged or is not an Excel workbook. Nothing was analysed.") from e
    data = [n for n in names if re.search(r"1\s*hz", n, re.I)]
    if not data:
        raise BadFile(f"{path.name} has no '1 Hz' sheet, so it is not an EPA road-test file.")
    for n in data:
        try:
            table = parse_data_sheet(wb.get_sheet_by_name(n).to_python(), n)

            def key(x):
                return re.sub(r"1\s*hz|xml|\s", "", x, flags=re.I).lower()

            info = next((x for x in names if "xml" in x.lower() and key(x) == key(n)), None)
            events = listed_events(wb.get_sheet_by_name(info).to_python()) if info else []
        except BadFile:
            raise
        except Exception as e:
            raise BadFile(f"{path.name}: sheet '{n}' is damaged. Nothing was analysed.") from e
        family = path.stem.upper().removesuffix("-TEST-DATA")
        # "FCEXH0408BAP Test 223-2 1 Hz" and "208-2-1Hz-DCEXH0408BAP" both become "223-2" / "208-2"
        short = re.split(r"[\s-]*1\s*hz", n, flags=re.I)[0].split("Test")[-1].strip()
        yield f"{family}_{short}", f"{family}_{re.split(r'[-_]', short)[0]}", table, events


def build_cache(path, cache):
    """Convert one workbook to Parquet and return one audit row per test."""
    audit = []
    for test, truck, d, events in read_workbook(path):
        d.to_parquet(Path(cache) / f"{truck}__{test}.parquet", index=False)
        found = [d.time_s[a] for a, _ in runs(d.nte_zone == 1, 30)]
        starts = list(clock_to_seconds([a for a, _ in events])) if events else []
        matched, shift = match_starts(found, starts), 0.0
        if not matched and len(found) == len(starts) > 1:  # two clocks: the same constant shift for every event
            shift = float(np.median(np.sort(found) - np.sort(starts)))
            matched = match_starts(found, [t + shift for t in starts])
        jump = d.time_s.diff().iloc[1:]
        audit.append(
            dict(
                test=test,
                truck=truck,
                rows=len(d),
                time_jumps=int(((jump - 1).abs() > 0.5).sum()),
                no_engine_pct=round(d.power_kw.isna().mean() * 100, 1),
                zero_pct=round((d.zero_check == 1).mean() * 100, 1),
                cold_pct=round((d.cold == 1).mean() * 100, 1),
                regen_pct=round((d.regen == 1).mean() * 100, 1),
                listed=len(starts),
                found=len(found),
                matched=matched,
                clock_shift_s=round(shift, 1),
            )
        )
    return audit


if __name__ == "__main__":
    source, cache = Path(sys.argv[1]), Path(sys.argv[2])
    cache.mkdir(parents=True, exist_ok=True)
    rows = []
    for p in sorted(source.glob("*.xlsx")):
        try:
            rows += build_cache(p, cache)
        except BadFile as e:
            print("SKIPPED:", e)
    if not rows:
        sys.exit("No usable file was found.")
    table = pd.DataFrame(rows)
    table.to_csv(cache / "audit.csv", index=False)
    print(table.to_string(index=False))
    print(
        f"{table.truck.nunique()} trucks, {len(table)} tests, {table.rows.sum()} rows; events matched {table.matched.sum()} of {table.listed.sum()}, found {table.found.sum()}"
    )
