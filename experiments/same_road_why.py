"""Why the Same Road score failed. Looked at after the exam, so nothing here is a test. python experiments/same_road_why.py"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, "experiments")
from same_road import Road, fresh, gaps, judge, seen  # noqa: E402

if __name__ == "__main__":
    old = seen()
    new = fresh(set(old.family))
    road = Road().fit(old)
    first = old.file.str[:2] == "20"  # 2011_... to 2015_..., the others are 2016 and 2018
    late = Road().fit(old[~first])
    lines = [
        "years, recordings, typical cool / hot gap, NOx at exhaust below 200 C against 250 to 300 C in one recording (middle recording)"
    ]
    for name, d in (("2011 to 2015", old[first]), ("2016 and 2018", old[~first]), ("2017, 2019, 2021", new)):
        d = d.assign(raw=d.y)
        cool = (
            d[d.exhaust_10 < 200].groupby("file").y.median()
            - d[d.exhaust_10.between(250, 300)].groupby("file").y.median()
        )
        g = gaps(d, "raw")[0]["cool / hot exhaust"]
        share = (d.exhaust_10 < 200).groupby(d.file).mean().median()
        lines.append(
            f"{name:18s}{d.file.nunique():4d}  {np.exp(g.median()):.2f}x  {np.exp(cool.median()):.2f}x (n={cool.notna().sum()})  time below 200 C {share:.0%}"
        )
    new["raw"] = new.y
    for name, m in (("all years", road), ("2016 and 2018 only", late)):
        new["score"] = m.remove(new)
        change, rules = judge(new)
        lines.append(f"\nexam recordings, model from {name}: {rules['R1'][1]}; {rules['R2'][1]}")
        if m is road:
            g = pd.DataFrame({"gap": gaps(new, "raw")[0].mean(axis=1), "change": change}).dropna()
            for part, x in g.groupby(pd.qcut(g.gap, 3, labels=["small", "middle", "large"]), observed=True):
                lines.append(
                    f"  {part} gap before: {np.exp(x.gap.mean()):.2f}x -> {np.exp((x.gap + x.change).mean()):.2f}x, {len(x)} recordings"
                )
    text = "\n".join(lines)
    Path("experiments/same_road_why.txt").write_text(text + "\n", encoding="utf8")
    print(text)
