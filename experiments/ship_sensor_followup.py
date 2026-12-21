"""Written AFTER rule S3 failed: why, and what the same idea can do once the causes are handled. No pass rule."""

import numpy as np
import pandas as pd

from ship_sensor_test import CYL, HOUR, ROOT, cylinders, hours

TOP = 599.5  # the gauge stops at 600 C


def frozen(d):
    """Minutes in which one cylinder sits at the top of the scale while the middle of the others is 150 C lower."""
    m = d.groupby(d.timestamp.dt.floor("min"))[CYL].median()
    rest = pd.DataFrame({c: m[[k for k in CYL if k != c]].median(axis=1) for c in CYL})
    return m, (m >= TOP) & (rest < TOP - 150)


def main():
    d, gap = cylinders()
    m, bad = frozen(d)
    lines = ["Real sensor failure, found by comparing each cylinder with the other five"]
    for c in CYL:
        t = m.index[bad[c]]
        if len(t):
            rest = m.loc[t, [k for k in CYL if k != c]]
            lines.append(
                f"  {c}: reads 600 C in {len(t)} recorded minutes from {t[0]} to {t[-1]}; the other five between {rest.min().min():.0f} and {rest.max().max():.0f} C"
            )
    keep = ~d.timestamp.dt.floor("min").isin(m.index[bad.any(axis=1)]) & (d[CYL] < TOP).all(axis=1)
    d, gap = d[keep].reset_index(drop=True), gap[keep].reset_index(drop=True)
    h = hours(pd.concat([gap, d[CYL].mean(axis=1).rename("heat"), d.engine_rpm], axis=1))
    a, b = int(len(h) * 0.4), int(len(h) * 0.7)
    x = np.column_stack([np.ones(len(h)), h.heat, h.engine_rpm])
    clean = h[CYL] - np.column_stack([x @ np.linalg.lstsq(x[:a], h[c][:a], rcond=None)[0] for c in CYL])
    seen = h.heat.between(*h.heat[:a].quantile([0.05, 0.95])) & h.engine_rpm.between(
        *h.engine_rpm[:a].quantile([0.05, 0.95])
    )
    lines += [
        "",
        f"Hours at a speed and heat that the normal part had seen: {seen[b:].sum()} of {len(h) - b} in the test part",
    ]
    for name, use in (("all hours", pd.Series(True, h.index)), ("only hours like the normal part", seen)):
        mid, test = clean[a:b][use[a:b]], clean[b:][use[b:]]
        limit = np.percentile(mid.abs().max(axis=1), 99)
        found = {
            n: np.mean(
                [((test + np.where(np.arange(6) == k, n, -n / 5)).abs().max(axis=1) > limit).mean() for k in range(6)]
            )
            for n in (25, 30, 40, 50)
        }
        lines.append(
            f"{name}: limit {limit:.1f} C, unchanged alarms {(test.abs().max(axis=1) > limit).mean():.0%}, simulated "
            + ", ".join(f"+{n} C found {v:.0%}" for n, v in found.items())
        )
    text = "\n".join(lines)
    (ROOT / "experiments/ship_sensor_followup.txt").write_text(text, encoding="utf8")
    print(text)


if __name__ == "__main__":
    main()
