"""Two real blocked-injector runs that this project had not opened. Rules: docs/UNSEEN_ENGINE_RULE.md

The ship idea on the test engine: is one cylinder weaker than the other two, compared with how it usually is at this load?
python experiments/injector_test.py          normal parts and other faults only
python experiments/injector_test.py sealed   the two injector runs, opened once
"""
import sys

import numpy as np
import pandas as pd

from marine_test import DATA, FAULTS, ROOT

PEAK = [f"Max. In-Cylinder Press. No.{i}" for i in (1, 2, 3)]
NEAR = 300                                                      # Nm: how close the load must be to count as "this load"


def blocks(path, state=None):
    """One row per minute: torque and the gap of each cylinder's peak pressure to the other two, in %."""
    d = pd.read_csv(path, skiprows=[1, 2], low_memory=False).apply(pd.to_numeric, errors="coerce")
    d = d.where(d < 1e6)
    if state is not None:
        d = d[d["Anomaly State"] == state]
    time = d["Time_rel"] if "Time_rel" in d else d["Time"]
    gap = pd.DataFrame({i + 1: 100 * (d[c] / d[[k for k in PEAK if k != c]].mean(axis=1) - 1) for i, c in enumerate(PEAK)})
    return gap.assign(torque=d["Shaft Torque"]).groupby((time // 60).astype("Int64")).median().dropna()


def usual(torque, normals):
    """The usual gaps at this torque: every normal run counts the same, however long it is."""
    rows, weight = [], []
    for n in normals:
        w = np.exp(-.5 * ((n.torque - torque) / NEAR) ** 2)
        if w.max() > .1:
            rows.append(np.average(n[[1, 2, 3]], axis=0, weights=w)); weight.append(w.max())
    return np.average(rows, axis=0, weights=weight)


def drop(part, normals):
    """Lowest cylinder against its usual gap, for a whole steady part."""
    g = part[[1, 2, 3]].median().to_numpy() - usual(part.torque.median(), normals)
    return g.min(), int(g.argmin()) + 1


def main(sealed):
    reference = blocks(DATA / "Reference_Data.csv")
    files = [(f, p) for folder, f in FAULTS.items() for p in sorted((DATA / folder).glob("*.csv"))]
    normal, other = [blocks(p, 0) for _, p in files], [blocks(p, 1) for _, p in files]
    left_out = [drop(n, [reference] + normal[:i] + normal[i + 1:]) for i, n in enumerate(normal)]
    limit = [1.2 * max(-v for j, (v, _) in enumerate(left_out) if j != i) for i in range(len(normal))]      # each run is judged by a limit from the others
    rows = []
    for i, (f, p) in enumerate(files):
        for kind, (v, c) in (("normal part", left_out[i]), (f, drop(other[i], [reference] + normal))):
            rows.append(dict(run=p.stem, what=kind, drop=v, cylinder=c, limit=-limit[i], alarm=v < -limit[i]))
    t = pd.DataFrame(rows)
    quiet, wrong = t[t.what == "normal part"].alarm.sum(), t[t.what != "normal part"].alarm.sum()
    out = []
    if sealed:
        every = 1.2 * max(-v for v, _ in left_out)
        for p in sorted((DATA / "Injector_Nozzle").glob("*.csv")):
            b = blocks(p)
            for step, g in b.groupby((b.torque / 500).round().astype(int) * 500):
                if len(g) >= 5:
                    v, c = drop(g, [reference] + normal)
                    out.append(dict(run="one hole blocked" if "Nozzle1" in p.stem else "two holes blocked", what=f"{step} Nm, {len(g)} minutes", drop=v, cylinder=c, limit=-every, alarm=v < -every))
        s = pd.DataFrame(out)
        t = pd.concat([t, s], ignore_index=True)
        t.to_csv(ROOT / "experiments/injector_result.csv", index=False)
    mark = lambda ok: "PASS" if ok else "FAIL"
    lines = ["Drop of the weakest cylinder's peak pressure against its usual gap (%)", t.round(1).to_string(index=False), ""]
    if sealed:
        right = (s.alarm & (s.cylinder == 3)).sum()
        lines.append(f"N1 injector load steps with an alarm on cylinder 3  {right}/{len(s)}  {mark(right >= .7 * len(s))}")
    lines += [f"N2 normal parts with an alarm                       {quiet}/13  {mark(quiet <= 2)}", f"N3 other faults called a weak cylinder              {wrong}/13  {mark(wrong <= 2)}"]
    if sealed:
        (ROOT / "experiments/injector_result.txt").write_text("\n".join(lines), encoding="utf8")
    print("\n".join(lines))


if __name__ == "__main__":
    main("sealed" in sys.argv)
