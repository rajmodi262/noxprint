"""Recheck 1.4 on previously seen evaluation data, including the five-column CSV conversion."""

from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, "src")
from noxprint import analyse, csv_input  # noqa: E402


def evaluate():
    model = analyse.load_model()
    for path in sorted(Path("data/cache/sealed").glob("*.parquet")):
        if path.name.startswith("GCEXH0408BAP_229__"):
            continue
        d = pd.read_parquet(path)
        table = d[list(csv_input.FIELDS)].astype(str)
        csv = csv_input.convert(table, csv_input.guess(list(table.columns)))
        for source, trip in [("EPA", d), ("CSV", csv)]:
            for fault, size in [
                ("healthy", 0),
                ("less NOx removed", 5),
                ("less NOx removed", 10),
                ("sensor drift", 10),
                ("sensor stuck", 0),
            ]:
                r = analyse.analyse(trip, model, fault, size)
                valid = r["status"] != "short"
                yield dict(
                    source=source,
                    fault=f"{fault} {size}",
                    evaluated=int(valid),
                    flagged=r["status"] == "pattern",
                    checks=len(r.get("flagged", [])),
                    skipped=r.get("skipped_checks", 0),
                    forecast=r.get("outlook") is not None,
                    share=r.get("share", 0) * 100 if valid else None,
                )


if __name__ == "__main__":
    d = pd.DataFrame(evaluate())
    t = d.groupby(["source", "fault"]).agg(
        trips=("evaluated", "size"),
        scored=("evaluated", "sum"),
        any_alarm=("flagged", "sum"),
        checks=("checks", "sum"),
        skipped=("skipped", "sum"),
        forecast=("forecast", "sum"),
        avg_pct=("share", "mean"),
    )
    text = "1.4 reanalysis on previously used recordings. Equal weight per scored engine. CSV conversion in memory.\n"
    text += t.round(3).to_string() + "\n"
    text = "\n".join(line.rstrip() for line in text.splitlines()) + "\n"
    print(text)
    Path("experiments/check_v14.txt").write_text(text, encoding="utf-8")
