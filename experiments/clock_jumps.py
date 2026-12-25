"""What the app says about every recording whose clock jumps, and about the 2011 to 2015 set. Writes clock_jumps.txt"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

sys.path.insert(0, "src")
from noxprint import analyse  # noqa: E402


def judge(path):
    d = pd.read_parquet(path)
    try:
        full = analyse.fill_clock(d)
        blank = len(full) - len(d)
    except ValueError:
        blank = None
    r = analyse.analyse(d, analyse.load_model())
    clock = "refused" if blank is None else "filled" if blank else "regular"
    alarm = r["status"] == "pattern"
    return dict(set=path.parent.name, file=path.stem.split("__")[0][:28] + " " + path.stem.split("__")[1][-9:], clock=clock,
                blank=blank or 0, judged=r["status"] != "short", alarm=alarm, why=r.get("why_short", "")[:60])  # fmt: skip


if __name__ == "__main__":
    files = sorted(p for p in Path("data/cache").glob("*/*.parquet"))
    with ProcessPoolExecutor(8) as pool:
        t = pd.DataFrame(pool.map(judge, files, chunksize=4))
    g = t.groupby(["set", "clock"]).agg(recordings=("file", "size"), judged=("judged", "sum"), alarm=("alarm", "sum"))
    text = "Nothing added to any recording. Until 3.0.2 only a regular clock was accepted.\n" + g.to_string()
    text += "\n\n" + t[t.clock != "regular"].to_string(index=False) + "\n"
    text = "\n".join(line.rstrip() for line in text.splitlines()) + "\n"
    Path("experiments/clock_jumps.txt").write_text(text, encoding="utf-8")
    print(text)
