"""Written AFTER rule L2 failed: why do fault-free parts alarm on the petrol engine, and what stops it?

Seen data: a second look, not a new test. Limits and all other steps are those of the locked test.
"""

import re
import zipfile

import pandas as pd

from second_engine_test import ROOT, START, ZIP, gaps, judge, learn, limits, read


def main():
    names = [n for n in zipfile.ZipFile(ZIP).namelist() if n.startswith("ftp75city2_f_")]
    runs = {n: read(n) for n in sorted(names)}
    wltp, ftp = [read("wltp_NF.csv"), read("wltp_NF_2.csv")], read("ftp75city2_NF.csv")
    limit = limits(wltp)
    minute = gaps(ftp, learn(wltp))[0].pim.groupby(ftp.index // 60).median()
    lines = [
        "Why fault-free parts alarm on the petrol engine. A second look, not a new test.",
        f"Normal learned in one driving cycle misses the manifold pressure of the fault-free run in the other cycle by {minute.min():+.0%} to {minute.max():+.0%}, minute by minute.",
        "",
    ]
    for name, normal in (("the first cycle only (locked test)", wltp), ("both cycles", [*wltp, ftp])):
        coef, rows = learn(normal), []
        for n, d in runs.items():
            rows.append(dict(fault=re.search(r"_f_(\w+)_", n)[1], **judge(d, coef, limit)))
        t = pd.DataFrame(rows)
        lines.append(
            f"Normal from {name}: {t.before.sum()} of 18 parts before the fault alarm, {t.alarm.sum()} of 18 faults found, {(t.alarm & (t.fault == t.named)).sum()} named right"
        )
    lines += ["", f"All parts before the fault are the first {START} s of the same cycle, so they are much alike."]
    (ROOT / "experiments/second_engine_quiet.txt").write_text("\n".join(lines), encoding="utf8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
