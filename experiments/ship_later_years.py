"""Ship cylinders by day against their recent past. Rules S7 and S8: docs/SHIP_LATER_YEARS_RULE.md

python experiments/ship_later_years.py          2022 only, sets the limit
python experiments/ship_later_years.py sealed   2023 to 2025, opened once
"""

import sys

import numpy as np

from ship_test import CYL, ROOT, against_others, main_engine

BLOCK, BACK, LEAST = 24, 480 // 24, 240 // 24  # rounds in a block; blocks in the past; blocks needed to start


def blocks(d):
    """Cylinder gaps, load and speed of each full block of 24 rounds."""
    day = np.arange(len(d)) // BLOCK
    full = np.bincount(day) == BLOCK
    mean = lambda x: x.groupby(day).mean().to_numpy()[full]
    return mean(against_others(d)), np.column_stack([mean(d[CYL].mean(axis=1)) / 20, mean(d.Engine_RPM) / 50])


def moved(gap, at, t):
    """How far block t is from what its own past says for this load and speed."""
    past = slice(max(0, t - BACK), t)
    middle = at[past].mean(axis=0)
    x = np.column_stack([np.ones(len(at[past])), at[past] - middle])
    line = np.linalg.solve(x.T @ x + np.diag([0, 2, 2]), x.T @ gap[past])  # the 2 holds back a line from few points
    return gap[t] - np.r_[1, at[t] - middle] @ line


def extra(cylinder, size):
    """A hotter cylinder also lowers the gap of the other five."""
    return np.where(np.arange(6) == cylinder, size, -size / 5)


def year(d, limit=None):
    gap, at = blocks(d)
    r = np.array([moved(gap, at, t) for t in range(LEAST, len(gap))])
    limit = limit or np.percentile(np.abs(r).max(axis=1), 99)
    alarm = lambda x: np.abs(x).max(axis=1) > limit
    found = {n: np.mean([alarm(r + extra(k, n)).mean() for k in range(6)]) for n in (15, 25, 40)}
    slow = []  # grows to 25 C in 10 blocks and is then part of its own past
    for t in range(LEAST, len(gap) - 10):
        for k in range(6):
            g = gap.copy()
            g[t : t + 10] += np.outer(np.arange(1, 11) / 10, extra(k, 25))
            slow.append(any(np.abs(moved(g, at, i)).max() > limit for i in range(t, t + 10)))
    return limit, len(r), alarm(r).mean(), found, np.mean(slow)


def main(sealed):
    d = main_engine()[1]
    part = lambda y: d[d.year == y].reset_index(drop=True)
    tell = lambda y, r: (
        f"{y}: {r[1]} blocks, unchanged alarms {r[2]:.0%}, simulated "
        + ", ".join(f"+{n} C {v:.0%}" for n, v in r[3].items())
        + f", +25 C growing over 240 rounds {r[4]:.0%}"
    )
    first = year(part(2022))
    lines = [f"Limit {first[0]:.1f} C, set on 2022", tell("2022 (the method was built on it)", first)]
    if sealed:
        later = {y: year(part(y), first[0]) for y in (2023, 2024, 2025)}
        lines += [tell(y, r) for y, r in later.items()]
        found, quiet = (min(later[y][3][25] for y in (2023, 2024)), max(later[y][2] for y in (2023, 2024)))
        lines += [
            f"S7 simulated +25 C found, worse year {found:.0%}  {'PASS' if found >= 0.8 else 'FAIL'}",
            f"S8 unchanged alarms, worse year      {quiet:.0%}  {'PASS' if quiet <= 0.1 else 'FAIL'}",
        ]
        (ROOT / "experiments/ship_later_years.txt").write_text("\n".join(lines), encoding="utf8")
    print("\n".join(lines))


if __name__ == "__main__":
    main("sealed" in sys.argv)
