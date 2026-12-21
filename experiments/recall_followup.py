"""Looks made AFTER the recall test, so they explain it but prove nothing new. Writes recall_followup.txt"""

import glob, re, sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd

sys.path.insert(0, "experiments")
from recall_test import auc, level, RECALLED

if __name__ == "__main__":
    f = [
        p
        for p in glob.glob("data/cache/2016/*.parquet")
        + glob.glob("data/cache/2018/*.parquet")
        + glob.glob("data/cache/sealed/*.parquet")
        if not re.search("DCEXH0408BAP|0729XBA", p)
    ]
    with Pool(8) as p:
        v = p.map(level, f)
    o = pd.DataFrame({"engine": [re.sub(r"-\d$", "", Path(x).stem.split("__")[0]) for x in f], "level": v}).dropna()
    o["family"] = o.engine.str.replace("2016-", "").str.split("_").str[0]
    o = o.groupby("engine").agg(family=("family", "first"), level=("level", "median"))
    own = o[o.family.str.match("^.CEXH")]
    t = pd.read_csv("experiments/recall_result.csv")
    e = (
        t.groupby("engine")
        .agg(
            family=("family", "first"),
            recalled=("recalled", "first"),
            level=("level", "median"),
            miles=("miles", "median"),
        )
        .dropna(subset=["level"])
    )
    R, C = e[e.recalled], e[~e.recalled]
    say = [
        f"Same maker, later families that are not on the recall list: {len(own)} engines in {own.family.nunique()} families, middle {own.level.median():.2f}, {100 * (own.level > 0.5942).mean():.0f}% above the limit. The limit was partly set with them.",
        f"  recalled engines are higher in {100 * auc(R.level, own.level):.0f}% of pairs",
    ]
    for lo, hi in ((0, 60e3), (60e3, 150e3), (150e3, 1e7)):
        r, c = R[(R.miles > lo) & (R.miles <= hi)], C[(C.miles > lo) & (C.miles <= hi)]
        say.append(
            f"Mileage {lo / 1e3:.0f} to {hi / 1e3:.0f} thousand: recalled {r.level.median():.2f} ({len(r)} engines, {100 * (r.level > 0.5942).mean():.0f}% above), comparison {c.level.median():.2f} ({len(c)})"
        )
    for y, q in t.dropna(subset=["level"]).groupby("year"):
        a, b = q[q.recalled].level, q[~q.recalled].level
        say.append(
            f"Test year {y}: recalled {a.median():.2f} ({len(a)} trips)"
            + (f", comparison {b.median():.2f} ({len(b)} trips)" if len(b) else ", no comparison engines")
        )
    text = "\n".join(say)
    open("experiments/recall_followup.txt", "w").write(text)
    print(text)
