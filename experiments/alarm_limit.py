"""A calmer alarm rule. Rules: docs/ALARM_LIMIT_RULE.md. python experiments/alarm_limit.py seen | load | exam"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from noxprint import analyse, loader  # noqa: E402

CACHE = Path("data/cache")
CASES = [("healthy", 0), ("less NOx removed", 5), ("less NOx removed", 10), ("sensor drift", 10), ("sensor stuck", 0)]
LIMIT, IN_A_ROW = 0.96, 3


def longest(hit):
    """Length of the longest unbroken run of flagged checks."""
    edge = np.flatnonzero(np.diff(np.r_[0, np.asarray(hit, int), 0]))
    return int((edge[1::2] - edge[::2]).max(initial=0))


def judge(path):
    """Each case of one recording through the app's own analysis, with today's rule and the new one."""
    model, d, out = analyse.load_model(), pd.read_parquet(path), []
    for kind, size in CASES:
        r = analyse.analyse(d, model, kind, size)
        if r["status"] != "short":
            row = dict(file=path.stem, family=path.stem.split("_")[0], case=f"{kind} {size}", checks=len(r["flagged"]))
            out.append(row | {"today": bool(r["flagged"].any()), "new": longest(r["scores"] > LIMIT) >= IN_A_ROW})
    return out


def run(files):
    with ProcessPoolExecutor(8) as pool:
        return pd.DataFrame([r for part in pool.map(judge, files) for r in part])


def table(t):
    g = t.groupby("case", sort=False)
    return g.agg(recordings=("file", "size"), today=("today", "sum"), new=("new", "sum"))


def recordings(folder):
    """Every recording once: EPA sometimes stores the same one under two names, also across years."""
    seen, keep = {}, []
    others = [p for p in CACHE.glob("*/*.parquet") if p.parent.name != folder]
    for p in sorted(others) + sorted((CACHE / folder).glob("*.parquet")):
        d = pd.read_parquet(p, columns=["co2_gs", "nox_gs"])
        key = tuple(d.sum().round(1))
        if p.parent.name == folder:
            if key in seen:
                print("copy left out:", p.name, "=", seen[key])
            else:
                keep.append(p)
        seen.setdefault(key, p.name)
    return keep


def fill_unit(rows, where="sheet", parse=loader.parse_data_sheet):
    """Five 2017 sheets leave the unit of CO2 mass blank. Their values agree with the sheet that says g/s."""
    rows = [list(r) for r in rows]
    top = [[str(c).strip().lower() for c in r] for r in rows[:6]]
    names, units = next(r for r in top if "local_time" in r), next(i for i, r in enumerate(top) if "g/s" in r)
    column = names.index("co2_mass_sec")
    if not top[units][column]:
        rows[units][column] = "g/s"
    return parse(rows, where)


def load_one(path):
    loader.parse_data_sheet = fill_unit
    try:
        return loader.build_cache(path, CACHE / "2017")
    except loader.BadFile as e:
        return [dict(test=f"SKIPPED {e}")]


if __name__ == "__main__":
    step = sys.argv[1]
    if step == "seen":
        print(table(run(recordings("sealed"))).to_string())
    if step == "load":
        (CACHE / "2017").mkdir(exist_ok=True)
        with ProcessPoolExecutor(6) as pool:
            audit = [r for part in pool.map(load_one, sorted(Path("data/raw/2017").glob("*.xlsx"))) for r in part]
        print(pd.DataFrame(audit).to_string(index=False))
        print(len(recordings("2017")), "different recordings")
    if step == "exam":
        files = recordings("2017")
        t = run(files)
        T = table(t)
        n = int(T.recordings.iloc[0])
        share = T.div(T.recordings, axis=0) * 100
        false, ten = share.loc["healthy 0"], share.loc["less NOx removed 10"]
        rules = [
            ("N1", false.new <= 15, f"unchanged recordings with an alarm: {T.new.iloc[0]} of {n}, today {T.today.iloc[0]}"),
            ("N2", ten.new >= 70, f"10-point loss found: {ten.new:.0f}% of recordings, today {ten.today:.0f}%"),
            ("N3", ten.today - ten.new <= 15, f"10-point loss: {ten.today - ten.new:.0f} points fewer than today"),
            ("N4", share.loc["sensor stuck 0"].new >= 80, f"stuck sensor found: {share.loc['sensor stuck 0'].new:.0f}%"),
        ]  # fmt: skip
        lines = [f"Exam on EPA's 2017 recordings, opened once: {len(files)} recordings, {n} judged. All faults are simulated."]
        lines += ["", T.to_string(), "", "Unchanged recordings by engine family"]
        h = t[t.case == "healthy 0"]
        lines += [h.groupby("family").agg(judged=("file", "size"), today=("today", "sum"), new=("new", "sum")).to_string(), ""]
        lines += [f"{a} {'PASS' if ok else 'FAIL'}  {why}" for a, ok, why in rules] if n >= 15 else ["Fewer than 15 judged: no result"]
        text = "\n".join(x.rstrip() for x in "\n".join(lines).splitlines()) + "\n"
        Path("experiments/alarm_limit.txt").write_text(text, encoding="utf-8")
        print(text)
