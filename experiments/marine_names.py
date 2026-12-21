"""Second method for naming the marine faults. Written AFTER the first result: an improvement, not a new test.

One physical sign for each part. No fault run is used to learn the signs or the directions.
"""

import numpy as np
import pandas as pd

from marine_test import DATA, FAULTS, ROOT

SIGNS = {
    "Air filter blocked": "filter",
    "Air cooler dirty": "cooler",
    "Turbine worn": "outlet",
    "Water pump fault": "pump",
}
MINUTE, LONG = 60, 10  # seconds in a block, blocks in a check


def signs(d):
    """Each sign goes UP when its own part gets worse."""
    air = (
        d["Engine Speed"] * (d["Charge Air Press."] + 1.033) / (d["Charge Air IC Air Temp. Out"] + 273)
    )  # air flow, relative
    hot, cold, water = (
        d["Charge Air IC Air Temp. In"],
        d["Charge Air IC Air Temp. Out"],
        d["Charge Air IC Cooling Water Temp. In"],
    )
    return pd.DataFrame(
        {
            "filter": np.log(d["Compressor Filter Loss"].clip(lower=1) / air**2),  # pressure loss for the same air
            "outlet": np.log(d["Turbine Back Pressure"].clip(lower=1) / air**2),  # back pressure for the same gas
            "cooler": np.log(
                (cold - water).clip(lower=0.5) / (hot - water).clip(lower=0.5)
            ),  # heat the cooler leaves in the air
            "pump": -np.log(d["Sea Cooling Water Press."].clip(lower=0.01)),
        }
    )  # a sucking pump loses pressure


def load():
    for folder, fault in FAULTS.items():
        for path in sorted((DATA / folder).glob("*.csv")):
            d = pd.read_csv(path, skiprows=[1, 2], low_memory=False).apply(pd.to_numeric, errors="coerce")
            d = d.where(d < 1e5)
            block = (d.Time_rel // MINUTE).astype(int)
            s, state = signs(d).groupby(block).median(), d["Anomaly State"].groupby(block).max()
            ok = s[state == 0]
            mid = len(ok) // 2
            normal = ok[:mid].median()
            yield dict(
                fault=fault, load=int(path.stem.split("_")[-2]), held=ok[mid:] - normal, after=s[state == 1] - normal
            )


def smooth(x):
    return x.rolling(LONG, min_periods=LONG // 2).median().dropna(how="all")


def main():
    runs, rows = list(load()), []
    for i, r in enumerate(runs):
        limit = pd.DataFrame([smooth(o["held"]).max() for j, o in enumerate(runs) if j != i]).max().clip(lower=0.05)
        held, after = smooth(r["held"]) / limit, smooth(r["after"]) / limit
        hit = np.flatnonzero((after.max(axis=1) > 1).to_numpy())
        end = after.iloc[-len(after) // 3 :].median()
        named = next(f for f, s in SIGNS.items() if s == end.idxmax()) if len(hit) else "no alarm"
        rows.append(
            dict(
                fault=r["fault"],
                load=r["load"],
                false_alarm=bool((held.max(axis=1) > 1).any()),
                alarm=bool(len(hit)),
                minutes=hit[0] + LONG // 2 if len(hit) else np.nan,
                same_time=bool((after[: len(held)].max(axis=1) > 1).any()),
                named=named,
                times_limit=end.max(),
                second=end.drop(end.idxmax()).max(),
                not_measured=", ".join(end.index[end.isna()]),
            )
        )
    t = pd.DataFrame(rows)
    t.to_csv(ROOT / "experiments/marine_names.csv", index=False)
    text = "\n".join(
        [
            "Second method, made after the first result. Not a new test.",
            "",
            t.round(1).to_string(index=False),
            "",
            f"Found {t.alarm.sum()}/13, normal parts alarm {t.false_alarm.sum()}/13, named right {(t.named == t.fault).sum()}/13",
            f"Found when watched only as long as the normal part: {t.same_time.sum()}/13",
            f"Middle time to alarm: {t.minutes.median():.0f} minutes",
        ]
    )
    (ROOT / "experiments/marine_names.txt").write_text(text, encoding="utf8")
    print(text)


if __name__ == "__main__":
    main()
