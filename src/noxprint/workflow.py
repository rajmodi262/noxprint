"""Local, per-folder queue shared by the desktop and scheduled scans."""

import csv
import hashlib
import json
import os
import sqlite3
import sys
import time
from contextlib import closing, contextmanager
from datetime import date, datetime, timezone
from pathlib import Path

from . import analyse, batch, intelligence

VERSION = "3.0.3"
# Keep cached case IDs and team snapshots stable across UI patches.
ANALYSIS_VERSION = "3.0"
OLD_CLOCK = "Expected one row per second."
DEMO = (analyse.HOME / "samples").resolve()
STATES = (
    "Open",
    "Investigating",
    "Awaiting peer",
    "Action approved",
    "Verification pending",
    "Resolved",
    "Reopened",
    "Reviewed",
)
CLOSED = {"Reviewed", "Resolved"}
PRIORITIES = ("Routine", "High", "Urgent")
TYPES = ("Pattern", "High NOx", "Data issue", "No alert")
LIMITS = "Screening prototype only. Confirm independently. An unflagged trip may still have a fault. Do not use for safety or compliance."


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def digest(source):
    mark = hashlib.sha256()
    with source.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            mark.update(chunk)
    return mark.hexdigest()


def fingerprint(*values):
    return hashlib.sha256(json.dumps(values, ensure_ascii=False).encode()).hexdigest()


def store_path(folder):
    root = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "NOxPrint" / "queues-v3"
    return root / (fingerprint(os.path.normcase(str(folder.resolve()))) + ".sqlite3")


@contextmanager
def database(folder, *, write=True):
    path = store_path(folder)
    path.parent.mkdir(exist_ok=True, parents=True)
    with closing(sqlite3.connect(path, timeout=2)) as db, db:
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        db.execute("CREATE TABLE IF NOT EXISTS files(name TEXT PRIMARY KEY, mark TEXT, payload TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS history(id TEXT, entry TEXT)")
        db.execute("CREATE INDEX IF NOT EXISTS by_case ON history(id)")
        db.execute("CREATE TABLE IF NOT EXISTS runs(summary TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS metadata(id TEXT PRIMARY KEY, asset TEXT, day TEXT, service TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS attachments(hash TEXT PRIMARY KEY, content BLOB)")
        yield db


def history(db, key):
    return [json.loads(row[0]) for row in db.execute("SELECT entry FROM history WHERE id=? ORDER BY rowid", (key,))]


def current(item):
    return item["history"][-1] if item["history"] else dict(state=STATES[0], owner="", note="", reviewer="")


def active(item):
    return current(item)["state"] not in CLOSED and (item["category"] != "No alert" or bool(item["history"]))


def queue_order(item):
    event = current(item)
    return (
        event["state"] in CLOSED,
        -PRIORITIES.index(event.get("priority", "Routine")),
        TYPES.index(item["category"]),
    )


def save_settings(folder, settings):
    with database(folder) as db:
        db.executemany(
            "INSERT OR REPLACE INTO settings VALUES (?,?)",
            [(key, json.dumps(value)) for key, value in settings.items()],
        )


def setting(folder, key, value=None):
    with database(folder, write=value is not None) as db:
        if value is not None:
            db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(value)))
        row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None


def recent_runs(folder):
    with database(folder, write=False) as db:
        return [json.loads(r[0]) for r in db.execute("SELECT summary FROM runs ORDER BY rowid DESC LIMIT 20")]


def identity(folder, item, asset, day, service):
    asset = asset.strip()
    if not asset or len(asset) > 80:
        raise ValueError("Supply an engine ID of up to 80 characters.")
    day = date.fromisoformat(day).isoformat()
    with database(folder) as db:
        verify(db, item, folder)
        db.execute("INSERT OR REPLACE INTO metadata VALUES (?,?,?,?)", (item["id"], asset, day, service.strip()))
    item.update(asset=asset, date=day, service=service.strip())


def verify(db, item, folder):
    if item.get("sha256"):
        try:
            original = digest(Path(folder) / item["file"])
        except OSError as exc:
            raise ValueError("Recording unavailable. Check the folder and refresh.") from exc
        if original != item["sha256"]:
            raise ValueError("Recording changed on disk. Refresh and review the new recording.")
    data = db.execute("SELECT payload FROM files WHERE name=?", (item["file"],)).fetchone()
    key = item["id"]
    meta = db.execute("SELECT asset,day,service FROM metadata WHERE id=?", (key,)).fetchone()
    if (
        not data
        or not any(x["id"] == key for x in json.loads(data[0]))
        or history(db, key) != item["history"]
        or ((meta or ("", "", "")) != tuple(item.get(k, "") for k in ("asset", "date", "service")))
    ):
        raise ValueError("This case changed in another session. Copy your note, refresh and review it again.")


def attachment(folder, mark, target):
    with database(folder) as db:
        row = db.execute("SELECT content FROM attachments WHERE hash=?", (mark,)).fetchone()
    if not row or hashlib.sha256(row[0]).hexdigest() != mark:
        raise ValueError("Attachment missing or damaged.")
    with target.open("xb") as f:
        f.write(row[0])


def review(folder, item, state, owner, reviewer, note, priority="Routine", evidence=None):
    owner, reviewer, note = (v.strip() for v in (owner, reviewer, note))
    if state not in STATES or not owner or not reviewer or not note:
        raise ValueError("Enter an owner, reviewer and a decision or next step.")
    if priority not in PRIORITIES:
        raise ValueError("Choose a valid priority.")
    previous = current(item)["state"]
    if state == "Resolved" and previous != "Verification pending":
        raise ValueError("Record verification pending before resolving with evidence.")
    if state == "Reopened" and previous not in CLOSED:
        raise ValueError("Only closed investigations can be reopened.")
    entry = dict(state=state, owner=owner, reviewer=reviewer, note=note, time=utc(), priority=priority)
    if evidence:
        if (
            evidence.suffix.lower() not in {".txt", ".pdf", ".png", ".jpg", ".csv"}
            or evidence.stat().st_size > 5_000_000
        ):
            raise ValueError("Choose a PDF, image, CSV or TXT file up to 5 MB.")
        content = evidence.read_bytes()
        entry.update(attachment=evidence.name, hash=hashlib.sha256(content).hexdigest())
    with database(folder) as db:
        verify(db, item, folder)
        key = item["id"]
        if evidence:
            db.execute("INSERT OR IGNORE INTO attachments VALUES (?,?)", (entry["hash"], content))
        db.execute("INSERT INTO history VALUES (?,?)", (key, json.dumps(entry)))
    item["history"].append(entry)


def evidence(r, threshold):
    high = r["peer"] is not None and r["peer"] > analyse.PEER_LIMIT
    peer = (
        "Insufficient coverage"
        if r["peer"] is None
        else f"{r['peer']:.3f} g/kg CO2  ({'high' if high else 'within peer range'})"
    )
    base = dict(
        peer=peer,
        chart=[],
        forecast="Unavailable",
        interval="Insufficient recent coverage",
        flags="Unscored",
        checks="",
        baseline="Unavailable",
        peak="Unavailable",
    )
    if r["status"] == "short":
        return dict(
            base,
            category="Data issue",
            title="Unable to score",
            action=r["why_short"],
            detail=f"{r['windows']} usable windows. Minimum {r['needed']}." + batch.silence(r),
        )
    if r["status"] == "pattern":
        category, title, action = "Pattern", r["kind"][0].upper() + r["kind"][1:], r["advice"]
        if r["second"]:
            action += f" Alternative pattern: {r['second']}."
    elif high:
        category, title = "High NOx", "Elevated against peers"
        action = "No change alert. Compare with an earlier run and review catalyst performance under comparable load."
    elif r["silent_h"] > 0.5 or r["outside"]:
        category, title = "Data issue", "Limited evidence"
        action = "No change alert. Verify the recording and the operating range before interpretation."
    else:
        category, title = "No alert", "No persistent change detected"
        action = "Check the test context and any fault codes before closing this review."
    count, total = int(r["flagged"].sum()), len(r["flagged"])
    base.update(
        category=category,
        title=title,
        action=action,
        flags=f"{count} / {total}",
        checks=batch.timing(r),
        detail=" ".join((r.get("why", "") + batch.silence(r) + " " + batch.aside(r)).split()),
        peak=f"{r['top']:.3f}",
        baseline=f"{r['normal_median']:.3f} g/kg CO2",
        chart=[[float(h), float(s), bool(flag)] for h, s, flag in zip(r["flag_h"], r["scores"], r["flagged"])],
        threshold=threshold,
    )
    if r["outlook"] is not None:
        lo, mid, hi = r["outlook"]
        base.update(forecast=f"{mid:.2f}× usual", interval=f"Estimated range  {lo:.2f}–{hi:.2f}×")
    return base


def export_features(item, path):
    """Exact scoring inputs with full precision. Elapsed hours index each row."""
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["end_h", *item["columns"]])
        for (hour, _, _), inputs in zip(item["chart"], item["inputs"], strict=True):
            writer.writerow([hour, *("NaN" if x is None else x for x in inputs)])


def analyse_file(path, mark, model, demo, mapping=None):
    cases = []
    for number, (name, data, note) in enumerate(batch.trips(path, mapping)):
        data, note, clock = batch.fill_clock(data, note)
        raw = analyse.analyse(data, model, include_features=True)
        result = evidence(raw, model[2])
        if not clock:
            # Row offsets cannot be presented as elapsed minutes on a broken time base.
            result.update(signals={}, bands={})
        else:
            result.update(intelligence.context(data, raw, model))
        if "inputs" in raw:
            frame = raw["inputs"]
            result.update(
                columns=list(frame.columns), inputs=frame.astype(object).where(frame.notna(), None).values.tolist()
            )
        if demo and name == "Engine E":
            note += " Recorded catalyst code and failed official NOx test despite no change alert."
        cases.append(
            dict(
                result,
                id=fingerprint(mark, number, name),
                file=path.name,
                trip=name,
                source=note,
                demo=demo,
                analysed=utc(),
            )
        )
    if not cases:
        raise ValueError("No trips found in this file.")
    return cases


def scan(folder, progress=lambda done, total: None):
    start = time.perf_counter()
    folder = Path(folder).resolve()
    if not folder.is_dir():
        raise ValueError("Select an existing input folder.")
    demo = folder == DEMO
    items, reused, errors = [], 0, 0
    model = analyse.load_model()
    with database(folder) as db:
        paths = batch.recordings(folder)
        names = {p.name for p in paths}
        db.executemany(
            "DELETE FROM files WHERE name=?", [(n,) for (n,) in db.execute("SELECT name FROM files") if n not in names]
        )
        for i, path in enumerate(paths):
            progress(i, len(paths))
            mark = hit = original = None
            try:
                original = digest(path)
                choice = db.execute("SELECT value FROM settings WHERE key=?", ("mapping:" + path.name,)).fetchone()
                mapping = json.loads(choice[0]) or None if choice else None
                mark = fingerprint(
                    "studio-v3", ANALYSIS_VERSION, analyse.LIMITS_MARK, path.name, original, demo, mapping
                )
                hit = db.execute("SELECT payload FROM files WHERE name=? AND mark=?", (path.name, mark)).fetchone()
                # Until 3.0.2 any jump in the clock was refused. Such a stored result is analysed again under the same id.
                if hit and OLD_CLOCK in hit[0]:
                    hit = None
                if hit:
                    cases = json.loads(hit[0])
                    reused += 1
                else:
                    cases = analyse_file(path, mark, model, demo, mapping)
                    for case in cases:
                        case["sha256"] = original
                    json.dumps(cases, allow_nan=False)  # reject non-finite evidence for this file only
                    if digest(path) != original:
                        raise ValueError("Recording changed during import. Refresh when the transfer ends.")
            except Exception as exc:
                errors += 1
                error_key = fingerprint(ANALYSIS_VERSION, path.name, mark, str(exc))
                mark = None
                cases = [
                    dict(
                        category="Data issue",
                        title="Import failed",
                        trip=path.stem,
                        file=path.name,
                        demo=demo,
                        id=error_key,
                        sha256=original,
                        analysed=utc(),
                        source="Review file format and units.",
                        detail=str(exc).replace(str(folder) + os.sep, "") or type(exc).__name__,
                        action="Correct the input and refresh the folder.",
                        chart=[],
                        flags="Unscored",
                        checks="",
                        forecast="Unavailable",
                        interval="File could not be read",
                        peer="Unavailable",
                        baseline="Unavailable",
                        peak="Unavailable",
                    )
                ]
            if not hit or mark is None:
                db.execute(
                    "INSERT OR REPLACE INTO files VALUES (?,?,?)", (path.name, mark, json.dumps(cases, allow_nan=False))
                )
            for item in cases:
                item["history"] = history(db, item["id"])
                meta = db.execute("SELECT asset,day,service FROM metadata WHERE id=?", (item["id"],)).fetchone()
                item["asset"], item["date"], item["service"] = meta or ("", "", "")
                items.append(item)
        summary = dict(
            utc=utc(),
            files=len(paths),
            trips=len(items),
            reused=reused,
            errors=errors,
            scored=sum(bool(it["chart"]) for it in items),
            alerts=sum(it["category"] == "Pattern" for it in items),
            outside=sum(bool(it.get("outside")) for it in items),
            seconds=round(time.perf_counter() - start, 3),
        )
        db.execute("INSERT INTO runs VALUES (?)", (json.dumps(summary),))
    items.sort(key=queue_order)
    return items, summary


def command(args):
    try:
        if len(args) != 2 or args[0] != "--scan":
            raise ValueError("Use --scan FOLDER")
        from .reports import publish

        items, summary = scan(args[1])
        publish(Path(args[1]), items, summary)
        if sys.stdout:
            print(json.dumps(summary))
        return (2 if summary["errors"] else 0) if summary["files"] else 1
    except Exception as exc:
        if sys.stderr:
            print(exc, file=sys.stderr)
        return 1
