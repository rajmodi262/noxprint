"""Engines with a real catalyst code or a failed official NOx test, beside NOxPrint's two checks. Looked at after the recall test, so this is evidence to follow up, not a second sealed test."""

import re
import sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, "experiments")
import recall_test as T

LIMIT = 0.5942


def key(x):
    return re.sub(r"1\s*hz|xml|test|[\s_\-.()]", "", str(x).lower())


if __name__ == "__main__":
    c = pd.read_csv("experiments/fault_codes.csv")
    c["year"] = c.file.str.extract(r"^(201[1-5])-")[0]
    files = [
        (str(p), p.stem, s)
        for s, d in (("2016", "2016"), ("2018", "2018"), ("sealed", "sealed"), ("recall", "recall"))
        for p in sorted(Path(f"data/cache/{d}").glob("*.parquet"))
    ]
    with Pool(8, T.start) as p:
        lv = p.map(T.level, [f[0] for f in files])
        m = p.map(T.model_result, [f[0] for f in files])
    t = pd.DataFrame(
        [dict(file=Path(f[0]).name, set=f[2], level=v, status=q[0], pattern=q[1]) for f, v, q in zip(files, lv, m)]
    )

    def info(r):
        stem = Path(r.file).stem
        fam, test = (
            (stem.split("__")[0].split("_", 1)[1], stem.split("__")[1])
            if r.set == "recall"
            else (stem.split("_")[0].replace("2016-", ""), stem.split("__")[1].split("_", 1)[1])
        )
        year = stem[:4] if r.set == "recall" else None
        q = c[c.year == year] if year else c[c.year.isna()]
        f = key(fam)
        q = q[q.file.map(lambda x: T.family(x) if year else x).map(key).str.contains(f[:9], regex=False)]
        q = q[
            q.sheet.map(key).map(
                lambda s: (
                    s.replace(f, "").strip("v") == key(test)
                    or key(test) in s.replace(f, "").replace(key(T.family("2011-" + fam)), "")
                )
            )
        ]
        return q.iloc[0] if len(q) else None

    x = [info(r) for r in t.itertuples()]

    def num(v):
        return pd.to_numeric(v, errors="coerce")

    t["family"] = [
        Path(f).stem.split("__")[0].split("_", 1)[1]
        if s == "recall"
        else Path(f).stem.split("_")[0].replace("2016-", "")
        for f, s in zip(t.file, t.set)
    ]
    t["nox_pass_ratio"] = [np.nan if i is None else num(i.nox_pass_ratio) for i in x]
    t["official"] = ["" if i is None else str(i.passed)[:1] for i in x]
    t["codes"] = ["" if i is None else str(i.text) for i in x]
    t["action"] = ["" if i is None else str(i.action)[:300] for i in x]
    t["miles"] = [np.nan if i is None else num(str(i.miles)) for i in x]
    t["catalyst_code"] = t.codes.str.contains(r"SCR Catalyst (?:Conversion|System)", regex=True)
    t["high"] = t.level > LIMIT
    t.to_csv("experiments/real_faults.csv", index=False)
    say = [
        f"{len(t)} trips, info sheet found for {sum(i is not None for i in x)}",
        "",
        "Engines with a stored catalyst code:",
        t[t.catalyst_code][["file", "miles", "nox_pass_ratio", "official", "level", "high", "status", "pattern"]]
        .round(2)
        .to_string(index=False),
    ]
    v = t.dropna(subset=["level", "nox_pass_ratio"])
    bad = v.nox_pass_ratio < 0.9
    say += [
        "",
        f"Official NOx test (a pass ratio below 0.9 is a fail): {bad.sum()} of {len(v)} trips failed",
        f"  above the peer limit: {100 * v.high[bad].mean():.0f}% of the failed trips, {100 * v.high[~bad].mean():.0f}% of the passed ones",
        f"  among trips above the limit, {100 * bad[v.high].mean():.0f}% failed; among trips below it, {100 * bad[~v.high].mean():.1f}%",
        f"  a failed trip is higher than a passed one in {100 * T.auc(v.level[bad], v.level[~bad]):.0f}% of pairs",
        f"  rank correlation of level and pass ratio: {v.level.corr(v.nox_pass_ratio, 'spearman'):.2f}",
        "",
        v[bad][["file", "nox_pass_ratio", "official", "level", "high", "status", "pattern"]]
        .round(2)
        .sort_values("level")
        .to_string(index=False),
    ]
    text = "\n".join(say)
    open("experiments/real_faults.txt", "w", encoding="utf8").write(text)
    print(text)
