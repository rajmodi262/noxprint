"""Ship cylinders against the most similar hours of the recent past. Rules S5 and S6: docs/MORE_ENGINES_RULE.md"""
import sys

import numpy as np
import pandas as pd

import ship_test
from ship_sensor_followup import TOP, frozen
from ship_sensor_test import CYL, ROOT, cylinders, hours

START = 60                                                      # blocks needed before the first check


def gaps(g, heat, speed, back, near):
    """Each block's cylinder gaps minus the middle of its `near` most similar blocks among the last `back`."""
    out = np.full(g.shape, np.nan)
    for t in range(START, len(g)):
        j = np.arange(max(0, t - back), t)
        far = np.abs(heat[j] - heat[t]) + np.abs(speed[j] - speed[t])
        out[t] = g[t] - np.median(g[j[np.argsort(far, kind="stable")[:near]]], axis=0)
    return out


def check(g, heat, speed, back, near):
    a, b = int(len(g) * .4), int(len(g) * .7)
    r = gaps(g, heat, speed, back, near)
    limit = np.nanpercentile(np.abs(r[a:b]).max(axis=1), 99)
    test = r[b:][~np.isnan(r[b:, 0])]
    hit = lambda n: np.mean([(np.abs(test + np.where(np.arange(6) == k, n, -n / 5)).max(axis=1) > limit).mean() for k in range(6)])
    return limit, {n: hit(n) for n in (0, 15, 25, 40)}, len(test)


def line(name, r):
    limit, hit, n = r
    return f"{name}: limit {limit:.1f} C, {n} blocks tested, unchanged alarms {hit[0]:.0%}, simulated +15 C {hit[15]:.0%}, +25 C {hit[25]:.0%}, +40 C {hit[40]:.0%}"


def main():
    d, gap = cylinders()
    m, bad = frozen(d)
    keep = ~d.timestamp.dt.floor("min").isin(m.index[bad.any(axis=1)]) & (d[CYL] < TOP).all(axis=1)
    h = hours(pd.concat([gap[keep], d.loc[keep, CYL].mean(axis=1).rename("heat"), d.loc[keep, "engine_rpm"]], axis=1).reset_index(drop=True))
    data = h[CYL].to_numpy(), h.heat.to_numpy(), h.engine_rpm.to_numpy()
    tries = {(back, near): check(*data, back, near) for back in (60, 120, 250, 1000) for near in (5, 10, 20)}
    best = min(tries, key=lambda k: tries[k][0])                # the limit comes from the 40% to 70% part only
    lines = [f"Chosen on the sensor data: the {best[1]} most similar of the last {best[0]} running hours",
             line("Sensors, second look", tries[best])]
    if "sealed" in sys.argv:
        e = ship_test.main_engine()[1]
        e = e[e.year == 2022].reset_index(drop=True)
        block = np.arange(len(e)) // 12
        g = ship_test.against_others(e).groupby(block).mean().to_numpy()
        r = check(g, e[ship_test.CYL].mean(axis=1).groupby(block).mean().to_numpy(), e.Engine_RPM.groupby(block).mean().to_numpy(), *best)
        lines += [line("Hand-written rounds 2022, new exam", r),
                  f"S5 simulated +25 C found {r[1][25]:.0%}  {'PASS' if r[1][25] >= .8 else 'FAIL'}",
                  f"S6 unchanged alarms      {r[1][0]:.0%}  {'PASS' if r[1][0] <= .1 else 'FAIL'}"]
    text = "\n".join(lines)
    (ROOT / "experiments/ship_recent_normal.txt").write_text(text, encoding="utf8")
    print(text)


if __name__ == "__main__":
    main()
