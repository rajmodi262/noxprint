"""When should the app name a second possible pattern? Made after the sealed test was opened: not a new test.

The margin is chosen on every second engine family and checked on the others. The frozen model is not changed.
Run: python experiments/second_pattern.py
"""

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from noxprint import features

ROOT = Path(__file__).parents[1]


def trips():
    """One row per engine and simulated fault that raised an alarm: the share of each pattern, as the app adds them up."""
    a = pd.read_parquet(ROOT / "data/cache/sealed.parquet").query("not extra").reset_index(drop=True)
    frozen = json.loads((ROOT / "models/frozen.json").read_text())
    p = joblib.load(ROOT / "models/noxprint.joblib").predict_proba(a[frozen["columns"]])
    on = (1 - p[:, 0] > frozen["limits"]["ML"]) & (a.kind != "healthy")
    share = (
        pd.DataFrame(p[on][:, 1:], columns=features.CLASSES[1:])
        .groupby([a[on][c].to_numpy() for c in ("truck", "kind", "size")])
        .sum()
    )
    share = share.div(share.sum(axis=1), axis=0)
    kind = share.index.get_level_values(1)
    best = share.idxmax(axis=1)
    second = share.where(share.lt(share.max(axis=1), axis=0)).idxmax(axis=1)
    return pd.DataFrame(
        {
            "family": share.index.get_level_values(0).str.split("_").str[0],
            "top": share.max(axis=1),
            "first": best == kind,
            "either": (best == kind) | (second == kind),
        }
    ).reset_index(drop=True)


def result(t, margin):
    two = t.top < margin
    right = np.where(two, t.either, t["first"])
    return dict(
        trips=len(t),
        first_right=t["first"].mean() * 100,
        with_second=right.mean() * 100,
        shown_two=two.mean() * 100,
        wrong_and_sure=((~t["first"]) & ~two).mean() * 100,
    )


if __name__ == "__main__":
    t = trips()
    families = sorted(t.family.unique())
    choose = t.family.isin(families[::2])
    margins = np.arange(0.5, 1, 0.05).round(2)
    table = pd.DataFrame([result(t[choose], m) for m in margins], index=margins)
    margin = next(
        m for m in margins if table.with_second[m] >= table.with_second.max() - 1
    )  # the smallest one that is about as good
    text = "\n".join(
        [
            "When to name a second pattern. Made after the sealed test was opened. Not a new test.",
            "",
            f"Choosing on {choose.sum()} trips of {len(families[::2])} engine families",
            table.round(1).to_string(),
            "",
            f"Margin chosen: {margin}",
            "",
            f"Other {len(families[1::2])} families",
            pd.Series(result(t[~choose], margin)).round(1).to_string(),
        ]
    )
    (ROOT / "experiments/second_pattern.txt").write_text(text, encoding="utf8")
    print(text)
