"""Second exam of the frozen software NOx sensor, on Texas. Rules: docs/NOX_SENSOR_TEXAS_RULE.md
python experiments/nox_sensor_texas.py ok | tx"""

import re
import sys

import pandas as pd
from joblib import Parallel, delayed
from nox_sensor import OUT, RAW, judge, load, sensor, summary


def slim(state):
    """The state file is too big for memory: keep the machine types that `load` keeps, as unchanged text."""
    small = RAW / f"plants/hourly-2024-{state}-turbines.csv"
    parts = pd.read_csv(RAW / f"plants/hourly-2024-{state}.csv", dtype=str, keep_default_na=False, chunksize=200_000)
    for i, d in enumerate(parts):
        keep = (
            d["Unit Type"].str.contains("Combined cycle|Combustion turbine")
            & d["Primary Fuel Type"].str.contains("Natural Gas")
            & ~d["NOx Controls"].str.contains("Catalytic")
        )
        d[keep].to_csv(small, mode="a" if i else "w", header=not i, index=False)
    return f"{state}-turbines"


def fourth(lines):
    """T4: the whole 95% range over plants, as printed with S1, lies above zero."""
    low = float(re.search(r"range over plants (-?[\d.]+) to", "\n".join(lines))[1])
    return f"T4 lower end of the range over plants above zero: {low:.1f}%  {'PASS' if low > 0 else 'FAIL'}"


def main(state):
    d = load(slim(state))
    p = pd.concat(Parallel(6)(delayed(sensor)(x) for _, x in d.groupby("unit")), ignore_index=True)
    t = summary(p)
    lines = [x.replace("S", "T", 1) if x[0] == "S" else x for x in judge(t, False)]
    gained = (t.sensor < t.own * 0.9).sum()
    text = "\n".join(
        [
            f"EPA hourly data 2024, {state.upper()}",
            *lines,
            fourth(lines),
            f"not a rule: {gained} of {len(t)} machines improved by more than a tenth",
            "",
            t.round(2).to_string(),
        ]
    )
    if state == "tx":
        (OUT / "nox_sensor_texas.txt").write_text(text + "\n", encoding="utf8")
    print(text)


if __name__ == "__main__":
    main(sys.argv[1])
