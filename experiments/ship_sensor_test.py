"""The ship again, with one reading per second. Rules: docs/MORE_ENGINES_RULE.md"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parents[1]
CYL = [f"cyl_{i}_temp_c" for i in range(1, 7)]
HOUR = 3600


def read(name):
    return pd.read_csv(ROOT / f"data/ship_sensors/{name}.csv", parse_dates=["timestamp"]).sort_values("timestamp").reset_index(drop=True)


def hours(d):
    """Averages of one running hour."""
    return d.groupby(np.arange(len(d)) // HOUR).mean()


def own_normal(value, by):
    """Takes out the straight-line effect of `by`, fitted on the first 40% of running time."""
    a = int(len(value) * .4)
    line = np.polyfit(by[:a], value[:a], 1)
    return value - np.polyval(line, by)


def split(x):
    h = hours(x)
    a, b = int(len(h) * .4), int(len(h) * .7)
    return h[:a], h[a:b], h[b:]


def cylinders():
    d = read("main_engine")
    d = d[d.engine_rpm.between(400, 1000) & d[CYL].apply(lambda s: s.between(100, 600)).all(axis=1)].reset_index(drop=True)
    total = d[CYL].sum(axis=1)
    gap = d[CYL].apply(lambda s: s - (total - s) / 5)
    return d, gap


def main():
    d, gap = cylinders()
    clean = gap.apply(lambda s: own_normal(s.to_numpy(), d.engine_rpm.to_numpy()))
    _, middle, test = split(clean)
    limit = np.percentile(middle.abs().max(axis=1), 99)
    same = (test.abs().max(axis=1) > limit).mean()
    size = {n: np.mean([((test + np.where(np.arange(6) == k, n, -n / 5)).abs().max(axis=1) > limit).mean() for k in range(6)]) for n in (10, 15, 25)}
    lines = [f"Main engine: {len(d) / HOUR:.0f} running hours, {len(test)} in the test part, limit {limit:.1f} C",
             f"S3 simulated +25 C found {size[25]:.0%}  {'PASS' if size[25] >= .8 else 'FAIL'}   (+15 C {size[15]:.0%}, +10 C {size[10]:.0%})",
             f"S4 unchanged alarms      {same:.0%}  {'PASS' if same <= .1 else 'FAIL'}", ""]
    g = []
    for side in ("port", "starboard"):
        e = read(f"generator_{side}")
        e = e[(e.generator_speed_rpm > 1700) & e.oil_pressure_bar.gt(1) & e.oil_temperature_c.gt(60)].reset_index(drop=True)
        ratio = own_normal(e.oil_pressure_bar.to_numpy(), e.oil_temperature_c.to_numpy()) / e.oil_pressure_bar[:int(len(e) * .4)].mean()
        _, middle, test = split(pd.DataFrame({"gap": ratio}))
        lim = np.percentile(middle.gap.abs(), 99)
        g.append((side, len(e) / HOUR, lim, ((test.gap - .1).abs() > lim).mean(), (test.gap.abs() > lim).mean()))
    for s, h, lim, found, quiet in g:
        lines.append(f"Generator {s}: {h:.0f} running hours, limit {lim:.1%}, 10% lower oil pressure found {found:.0%}, unchanged alarms {quiet:.0%}")
    lines += [f"G1 both at least 80%  {'PASS' if min(x[3] for x in g) >= .8 else 'FAIL'}",
              f"G2 both at most 10%   {'PASS' if max(x[4] for x in g) <= .1 else 'FAIL'}", ""]

    # no rule: do the sensors agree with the hand-written rounds?
    from ship_test import CYL as HAND, against_others, main_engine
    hand = main_engine()[1]
    hand = hand[hand.when >= d.timestamp.min()]
    lines.append("Middle gap of each cylinder to the other five (C)")
    lines.append("  sensors, Sep to Dec 2025     " + "  ".join(f"{x:+5.0f}" for x in gap.median()))
    if len(hand):
        lines.append(f"  hand rounds, same months     " + "  ".join(f"{x:+5.0f}" for x in against_others(hand).median()) + f"   ({len(hand)} rounds)")
        near = pd.merge_asof(hand.sort_values("when")[["when"] + HAND], d[["timestamp"] + CYL], left_on="when", right_on="timestamp",
                             direction="nearest", tolerance=pd.Timedelta("10min")).dropna()
        if len(near):
            lines.append("  hand minus sensor, same time " + "  ".join(f"{(near[a] - near[b]).median():+5.0f}" for a, b in zip(HAND, CYL)) + f"   ({len(near)} rounds)")
    month = gap.groupby(d.timestamp.dt.to_period("M")).median().round(0)
    lines += ["", "By month", month.to_string()]
    text = "\n".join(lines)
    (ROOT / "experiments/ship_sensor_result.txt").write_text(text, encoding="utf8")
    h = hours(pd.concat([d[["engine_rpm"] + CYL], clean.add_suffix("_gap")], axis=1)).round(2)
    h.insert(0, "start", d.timestamp[::HOUR].to_numpy()[:len(h)])
    h.to_csv(ROOT / "experiments/ship_sensor_hours.csv", index=False)
    print(text)


if __name__ == "__main__":
    main()
