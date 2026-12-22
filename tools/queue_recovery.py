"""Back up a Studio queue or restore a trusted backup into an unused v3 queue."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from noxprint import workflow as wf  # noqa: E402

TABLES = ("files", "history", "runs", "metadata", "settings", "attachments")


def readonly(path):
    return closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=3))


def validate(path):
    with readonly(path) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity check failed")
        objects = db.execute("SELECT type,name FROM sqlite_master WHERE type IN ('table','view','trigger')").fetchall()
        if set(objects) != {("table", t) for t in TABLES}:
            raise ValueError("Unexpected Studio queue schema")
        for table, col in (("history", "entry"), ("settings", "value"), ("runs", "summary"), ("files", "payload")):
            for (text,) in db.execute(f"SELECT {col} FROM {table}"):
                entry = json.loads(text)
                if table == "history" and "attachment" in entry:
                    if not db.execute("SELECT 1 FROM attachments WHERE hash=?", (entry.get("hash"),)).fetchone():
                        raise ValueError("Missing evidence attachment")
        for mark, data in db.execute("SELECT hash,content FROM attachments"):
            if hashlib.sha256(data).hexdigest() != mark:
                raise ValueError("Damaged evidence attachment")
        return {t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES}


def backup(folder, dest):
    folder = folder.resolve(strict=True)
    dest = dest.resolve()
    if not folder.is_dir() or dest.is_relative_to(folder):
        raise ValueError("Use an existing campaign and a new backup directory outside it")
    source = wf.store_path(folder)
    if not source.is_file():
        raise ValueError("No existing Studio queue for that campaign")
    dest.mkdir(parents=True, exist_ok=False)
    target = dest / "queue.sqlite3"
    with readonly(source) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)
    report = dict(
        format="noxprint-queue-v3",
        created=wf.utc(),
        analysis=wf.ANALYSIS_VERSION,
        queue=source.name,
        counts=validate(target),
        sha256=wf.digest(target),
    )
    with (dest / "manifest.json").open("x", encoding="utf8") as stream:
        json.dump(report, stream, indent=2)
    return report


def verify(dest):
    meta = json.loads((dest / "manifest.json").read_text("utf8"))
    target = dest / "queue.sqlite3"
    if meta.get("format") != "noxprint-queue-v3" or meta.get("analysis") != wf.ANALYSIS_VERSION:
        raise ValueError("Incompatible queue version")
    if not target.is_file() or wf.digest(target) != meta.get("sha256") or validate(target) != meta.get("counts"):
        raise ValueError("Backup does not match its manifest")
    return meta


def restore(dest, folder):
    folder = folder.resolve(strict=True)
    if not folder.is_dir() or dest.resolve().is_relative_to(folder):
        raise ValueError("Choose a campaign directory separate from the backup")
    meta = verify(dest)
    final = wf.store_path(folder)
    final.parent.mkdir(parents=True, exist_ok=True)
    if any(Path(str(final) + suffix).exists() for suffix in ("", "-wal", "-shm", "-journal")):
        raise FileExistsError("Queue already exists. Use a new campaign path.")
    with tempfile.TemporaryDirectory(dir=final.parent) as tmp:
        staging = Path(tmp) / "queue.sqlite3"
        shutil.copyfile(dest / "queue.sqlite3", staging)
        if wf.digest(staging) != meta["sha256"]:
            raise ValueError("Backup changed during restore")
        with closing(sqlite3.connect(staging)) as db, db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("DELETE FROM settings WHERE key IN ('export','watch')")
        counts = validate(staging)
        # Same-volume, atomic create. Never replace a concurrent Studio queue.
        os.link(staging, final)
    return dict(restored=counts, automation="disabled")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="mode", required=True)
    for name in ("backup", "verify", "restore"):
        cmd = subs.add_parser(name)
        cmd.add_argument("bundle", type=Path, help="Backup directory")
        if name != "verify":
            cmd.add_argument("campaign", type=Path, help="Recording folder")
    args = parser.parse_args()
    try:
        if args.mode == "backup":
            result = backup(args.campaign, args.bundle)
        elif args.mode == "restore":
            result = restore(args.bundle, args.campaign)
        else:
            result = verify(args.bundle)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
