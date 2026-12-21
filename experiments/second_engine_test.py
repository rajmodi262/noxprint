"""Own-normal test on a second engine (Linköping University test bench). Rules: docs/MORE_ENGINES_RULE.md

python experiments/second_engine_test.py          development runs (WLTP cycle)
python experiments/second_engine_test.py sealed   the closed runs (FTP-75 cycle), opened once
"""
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parents[1]
ZIP = ROOT / "data/liu_ice/trainingdata_2027.zip"
READINGS = {"waf": "air_mass_flow", "pim": "intake_manifold_pressure", "pic": "Intercooler_pressure"}
NAMES = {"waf": "Air flow sensor", "pim": "Manifold pressure sensor", "pic": "Intercooler pressure sensor", "iml": "Air leak"}
WINDOW, START, SETTLED = 60, 120, .2  # steady seconds in a check; fault start (s); "steady" = moved less than 20%


def read(name):
    with zipfile.ZipFile(ZIP) as z, z.open(name) as f:
        d = pd.read_csv(f)
    d = d.groupby((d.time // 1).astype(int)).mean()
    steady = np.all([d[c].rolling(5, center=True).std() / d[c] < SETTLED for c in ("engine_speed", "injected_fuel_mass")], axis=0)
    return d[steady]


def inputs(d):
    """Engine speed and fuel set the operating point. None of the tested sensors is used here."""
    s, f = np.log(d.engine_speed / 150), np.log(d.injected_fuel_mass / 1e-3)
    t = np.log(d.intercooler_temperature / 298)
    return np.column_stack([np.ones(len(d)), s, f, s * s, s * f, f * f, s ** 3, f ** 3, s * s * f, s * f * f, t])


def targets(d):
    out = {k: np.log(d[c]) for k, c in READINGS.items()}
    out["pic"] = out["pic"] - np.log(d.ambient_pressure)
    return pd.DataFrame(out)


def learn(runs):
    x, y = np.vstack([inputs(d) for d in runs]), pd.concat([targets(d) for d in runs])
    w = np.ones(len(y))
    coef = {}
    for k in y:                                                  # straight least squares, then far points count less
        for _ in range(10):
            b = np.linalg.lstsq(x * w[:, None], y[k] * w, rcond=None)[0]
            r = y[k] - x @ b
            w = np.sqrt(1 / np.maximum(1, np.abs(r) / (1.5 * np.median(np.abs(r)) + 1e-9))).to_numpy()
        coef[k] = b
        w = np.ones(len(y))
    return coef


def gaps(d, coef):
    """How far each sensor is from this engine's own normal: the middle of the last 60 steady seconds."""
    g = targets(d) - pd.DataFrame({k: inputs(d) @ b for k, b in coef.items()}, index=d.index)
    return g, g.rolling(WINDOW, min_periods=WINDOW // 2).median().dropna()


def limits(runs):
    """Each fault-free run is judged by the others; the largest gap, plus a fifth."""
    worst = []
    for i, r in enumerate(runs):
        worst.append(gaps(r, learn(runs[:i] + runs[i + 1:]))[1].abs().max())
    return (pd.DataFrame(worst).max() * 1.2).clip(lower=.02)     # 2%: the smallest change worth an alarm


def judge(d, coef, limit):
    raw, g = gaps(d, coef)
    over = (g.abs() / limit).max(axis=1)
    before, after = over[over.index < START], over[over.index >= START + 5]
    hit = after.index[after > 1]
    size = raw[raw.index >= START + 5].median()
    named = (size.abs() / limit).idxmax()
    late = d[d.index >= START + 5]
    if named == "waf" and size.waf < 0:                          # a leak matters most when the engine needs little air
        low = late.injected_fuel_mass < late.injected_fuel_mass.median()
        a = raw.waf[raw.index >= START + 5]
        if a[low].median() - a[~low].median() < -.05:
            named = "iml"
    return dict(before=bool((before > 1).any()), alarm=bool(len(hit)), seconds=hit[0] - START if len(hit) else np.nan,
                named=named, size=float(np.exp(size[named if named != "iml" else "waf"])) if len(hit) else np.nan)


def main(sealed):
    cycle = "ftp75city2" if sealed else "wltp"
    with zipfile.ZipFile(ZIP) as z:
        names = [n for n in z.namelist() if n.startswith(cycle + "_f_") and n.endswith(".csv")]
    normal = [read("wltp_NF.csv"), read("wltp_NF_2.csv")]
    coef, limit = learn(normal), limits(normal)
    rows = []
    for n in sorted(names):
        part, amount = re.search(r"_f_(\w+)_(\w+)\.csv", n).groups()
        rows.append(dict(fault=part, amount=amount, **judge(read(n), coef, limit)))
    t = pd.DataFrame(rows)
    free = judge(read("ftp75city2_NF.csv"), coef, limit) if sealed else None
    found, named = t.alarm.sum(), (t.alarm & (t.named == t.fault)).sum()
    false = t.before.sum() + (int(free["before"] or free["alarm"]) if sealed else 0)
    n, parts = len(t), len(t) + (1 if sealed else 0)
    lines = [t.round(3).to_string(index=False), "", "Limits: " + ", ".join(f"{NAMES[k]} {v:.1%}" for k, v in limit.items())]
    mark = (lambda ok: "PASS" if ok else "FAIL") if sealed else (lambda ok: "(development)")
    lines += [f"L1 faults found          {found}/{n}  {mark(found >= 14)}",
              f"L2 fault-free parts alarm {false}/{parts}  {mark(false <= 2)}",
              f"L3 right sensor named    {named}/{n}  {mark(named >= 12)}",
              f"Middle time to alarm: {t.seconds.median():.0f} s"]
    text = "\n".join(lines)
    (ROOT / f"experiments/second_engine_{'sealed' if sealed else 'development'}.txt").write_text(text, encoding="utf8")
    if sealed:
        t.assign(fault=t.fault.map(NAMES), named=t.named.map(NAMES)).to_csv(ROOT / "experiments/second_engine_result.csv", index=False)
    print(text)


if __name__ == "__main__":
    main("sealed" in sys.argv)
