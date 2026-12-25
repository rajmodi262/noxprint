"""Second try of the Same Road score, for older trucks with a catalyst. Rules: docs/SAME_ROAD_OLDER_RULE.md
python experiments/same_road_older.py dev | load | exam"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

sys.path[:0] = ["src", "experiments"]
from alarm_limit import recordings  # noqa: E402
from same_road import SPLITS, Road, fresh, gaps, one, seen, tidy  # noqa: E402

STRENGTH = 0.5  # half of the learned effect is taken out: a truck that reacts less than usual is then not overcorrected
RAW, CACHE = Path("data/raw/unseen"), Path("data/cache/unseen")


def everything():
    """All 276 recordings opened so far."""
    old = seen()
    return pd.concat(
        [old.assign(older=old.file.str[:2] == "20"), fresh(set(old.family)).assign(older=False)], ignore_index=True
    )


def corrected(road, d):
    return d.y - STRENGTH * (d.y - road.remove(d))


def judge(d):
    raw, new = gaps(d, "raw")[0].mean(axis=1).dropna(), gaps(d, "score")[0].mean(axis=1).dropna()
    change = new - raw
    engine = d.groupby("file").family.first().str[1:].reindex(change.index)  # the first letter is only the model year
    by = [x.to_numpy() for _, x in change.groupby(engine)]
    rng = np.random.default_rng(0)
    again = [np.concatenate([by[i] for i in rng.integers(0, len(by), len(by))]).mean() for _ in range(4000)]
    low, high = np.percentile(again, [2.5, 97.5])
    smaller, worse = -change.mean() / raw.mean() * 100, (change > np.log(1.1)).mean() * 100
    families = change.groupby(engine).mean().round(3)
    return {
        "O1": (
            smaller >= 10,
            f"mean gap {np.exp(raw.mean()):.2f}x -> {np.exp(new.mean()):.2f}x, {smaller:.0f}% smaller",
        ),
        "O2": (
            high < 0,
            f"mean change {change.mean():.3f} (95% range over {len(by)} engine families {low:.3f} to {high:.3f})",
        ),
        "O3": (worse <= 15, f"recordings with a gap more than 1.1 times larger: {worse:.0f}% of {len(change)}"),
    }, f"closer in {(change < 0).mean():.0%} of recordings; change by family: {families.to_dict()}"


def load():
    """Workbooks to parquet with the loader of the recall test, which knows the 2011 layout. No NOx value is shown."""
    import recall_test

    CACHE.mkdir(parents=True, exist_ok=True)
    recall_test.CACHE = CACHE
    rows = [r for p in joblib.Parallel(4)(joblib.delayed(load_file)(p) for p in sorted(RAW.glob("*.xlsx"))) for r in p]
    print(pd.DataFrame(rows)[["year", "family", "test", "rows", "codes"]].to_string(index=False, max_colwidth=60))


def load_file(path):
    import recall_test

    recall_test.CACHE = CACHE
    return recall_test.load_one(path)


def main(step):
    d = everything()
    if step == "dev":
        for a, b in GroupKFold(6).split(d, groups=d.family):
            d.loc[b, "score"] = corrected(Road().fit(d.iloc[a]), d.iloc[b])
        d = d[d.older].reset_index(drop=True)
        title = "Seen data: recordings of 2011 to 2015, model from other engine families"
    else:
        families, road = set(d.family), Road().fit(d)
        files = recordings("unseen")
        with ProcessPoolExecutor(8) as pool:
            d = tidy(list(pool.map(one, files)))
        d = d[~d.family.isin(families)].reset_index(drop=True)
        d["score"] = corrected(road, d)
        title = "Exam: eight EPA workbooks of 2011 to 2015, never opened before"
    d["raw"] = d.y
    rules, more = judge(d)
    lines = [
        title,
        f"{d.file.nunique()} recordings, {d.family.nunique()} engine families, {len(d)} five-minute windows",
        "",
    ]
    lines += [
        f"{k} {'(seen data)' if step == 'dev' else 'PASS' if ok else 'FAIL'}: {text}" for k, (ok, text) in rules.items()
    ]
    lines += ["", more, "", "typical gap, before and after"]
    raw, new = gaps(d, "raw"), gaps(d, "score")
    for k in SPLITS:
        x, y = np.exp(raw[0][k].median()), np.exp(new[0][k].median())
        lines.append(f"{k:20s}{x:.2f}x {y:.2f}x   rank agreement {raw[1][k]:.2f} {new[1][k]:.2f}")
    text = "\n".join(lines)
    Path(f"experiments/same_road_older_{step}.txt").write_text(text + "\n", encoding="utf8")
    print(text)


if __name__ == "__main__":
    load() if sys.argv[1] == "load" else main(sys.argv[1])
