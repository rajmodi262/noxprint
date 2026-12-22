"""Prepare a blind review sheet and score a separate set of returned labels."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import random
import secrets
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from noxprint import workflow as wf  # noqa: E402

FIELDS = ["trial_id", "outcome", "evidence_ref"]
OUTCOMES = {"confirmed_fault", "confirmed_control", "unknown"}


def prepare(folder, dest):
    folder = folder.resolve(strict=True)
    if dest.resolve().is_relative_to(folder):
        raise ValueError("Keep trial files outside the recording directory")
    if dest.exists():
        raise FileExistsError(dest)
    items, summary = wf.scan(folder)
    if not items:
        raise ValueError("No recordings")
    random.SystemRandom().shuffle(items)
    rows = []
    for item in items:
        result = "unscored" if not item["chart"] else ("alert" if any(c[2] for c in item["chart"]) else "quiet")
        rows.append(
            dict(
                trial_id=secrets.token_hex(12),
                case_id=item["id"],
                source=item["file"],
                trip=item["trip"],
                engine=item.get("asset", ""),
                result=result,
            )
        )
    dest.mkdir(parents=True)
    frozen = dest / "coordinator.json"
    frozen.write_text(
        json.dumps(
            dict(
                created=wf.utc(),
                demo=folder == wf.DEMO,
                version=wf.ANALYSIS_VERSION,
                limits=wf.analyse.LIMITS_MARK,
                import_errors=summary["errors"],
                rows=rows,
            ),
            indent=2,
        ),
        "utf8",
    )
    with (dest / "reviewer.csv").open("x", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        writer.writerows((r["trial_id"], "", "") for r in rows)
    return dict(cases=len(rows), demo=folder == wf.DEMO, coordinator_sha256=wf.digest(frozen))


def evaluate(frozen, labels, checksum):
    if wf.digest(frozen) != checksum:
        raise ValueError("Coordinator file changed after preparation")
    snapshot = json.loads(frozen.read_text("utf8"))
    cases = {r["trial_id"]: r for r in snapshot["rows"]}
    seen = set()
    counts = Counter()
    with labels.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != FIELDS:
            raise ValueError("Unexpected reviewer columns")
        for row in reader:
            key = row["trial_id"]
            truth = row["outcome"]
            if key in seen or key not in cases or None in row or truth not in OUTCOMES:
                raise ValueError(f"Invalid trial ID, duplicate or missing outcome at line {reader.line_num}")
            if truth != "unknown" and not (row["evidence_ref"] or "").strip():
                raise ValueError("Confirmed outcomes require independent evidence references")
            seen.add(key)
            counts[(truth, cases[key]["result"])] += 1
    if seen != set(cases):
        raise ValueError("Missing reviews. Use unknown for an unresolved case.")
    totals = {truth: {r: counts[truth, r] for r in ("alert", "quiet", "unscored")} for truth in sorted(OUTCOMES)}

    def rate(truth):
        t = totals[truth]
        n = t["alert"] + t["quiet"]
        return t["alert"] / n if n else None

    return dict(
        scope="sample rehearsal" if snapshot["demo"] else "operator supplied outcomes",
        unit="trip",
        cases=len(cases),
        import_errors=snapshot["import_errors"],
        scored=sum(t["alert"] + t["quiet"] for t in totals.values()),
        counts=totals,
        sensitivity_scored=rate("confirmed_fault"),
        false_alert_rate_scored=rate("confirmed_control"),
        analysis=snapshot["version"],
        limits=snapshot["limits"],
        coordinator_sha256=checksum,
        labels_sha256=wf.digest(labels),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True, dest="command")
    p = sub.add_parser("prepare")
    p.add_argument("campaign", type=Path)
    p.add_argument("output", type=Path)
    p = sub.add_parser("evaluate")
    p.add_argument("coordinator", type=Path)
    p.add_argument("labels", type=Path)
    p.add_argument("checksum")
    p.add_argument("output", type=Path)
    a = parser.parse_args()
    if a.command == "prepare":
        result = prepare(a.campaign, a.output)
    else:
        result = evaluate(a.coordinator, a.labels, a.checksum)
        with a.output.open("x", encoding="utf8") as f:
            json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))
