"""Written AFTER rule L2 failed. The normal does not fit the other driving cycle (second_engine_quiet.py), so each run now takes
its own normal from its first 100 seconds. Seen data: a second look, not a new test."""

import re
import zipfile

import numpy as np
import pandas as pd

from second_engine_test import NAMES, ROOT, WINDOW, ZIP, inputs, learn, read, targets

OWN = 100  # seconds; the faults start after 122


def main():
    names = [n for n in zipfile.ZipFile(ZIP).namelist() if n.endswith(".csv") and "MACOSX" not in n]
    runs = {n: read(n) for n in names}
    coef = learn([runs["wltp_NF.csv"], runs["wltp_NF_2.csv"]])

    def gaps(d):
        g = targets(d) - pd.DataFrame({k: inputs(d) @ b for k, b in coef.items()}, index=d.index)
        return g - g[g.index < OWN].median()

    def check(g):
        return g.rolling(WINDOW, min_periods=WINDOW // 2).median().dropna()

    quiet = {n: check(gaps(d)[lambda g: g.index >= OWN]).abs().max() for n, d in runs.items() if "_NF" in n}
    limit = (pd.DataFrame([v for n, v in quiet.items() if n.startswith("wltp")]).max() * 1.2).clip(lower=0.02)
    rows = []
    for n, d in runs.items():
        if not n.startswith("ftp75city2_f_"):
            continue
        part, amount = re.search(r"_f_(\w+)_(\w+)\.csv", n).groups()
        g = gaps(d)[lambda g: g.index >= 125]
        c = check(g)
        hit = c.index[(c.abs() / limit).max(axis=1) > 1]
        size = g.median()
        named = (size.abs() / limit).idxmax()
        rows.append(
            dict(
                fault=NAMES[part],
                added=int(amount) - 100,
                alarm=bool(len(hit)),
                seconds=hit[0] - 120 if len(hit) else np.nan,
                named=NAMES[named] if len(hit) else "no alarm",
                measured=100 * (np.exp(size[part]) - 1),
            )
        )
    t = pd.DataFrame(rows)
    t.to_csv(ROOT / "experiments/second_engine_followup.csv", index=False)
    free = bool((quiet["ftp75city2_NF.csv"] / limit).max() > 1)
    text = "\n".join(
        [
            "Second look: each run gets its own normal from its first 100 s",
            "",
            t.round(1).to_string(index=False),
            "",
            "Limits: " + ", ".join(f"{NAMES[k]} {v:.1%}" for k, v in limit.items()),
            f"Found {t.alarm.sum()}/18, named right {(t.named == t.fault).sum()}/18, the fault-free run alarms: {free} (only one such run)",
            f"Middle time to alarm: {t.seconds.median():.0f} s",
        ]
    )
    (ROOT / "experiments/second_engine_followup.txt").write_text(text, encoding="utf8")
    print(text)


if __name__ == "__main__":
    main()
