"""Written AFTER the marine result: does the direct filter sensor see the blocked air filter? No pass rule."""

import pandas as pd
from marine_test import BLOCK, DATA, ROOT

out = []
for path in sorted(DATA.glob("A[FC]_*/*.csv")) + sorted(DATA.glob("Turbine*/*.csv")):
    d = pd.read_csv(path, skiprows=[1, 2], low_memory=False)
    ok, bad = d[d["Anomaly State"] == 0], d[d["Anomaly State"] == 1]
    for s in ("Compressor Filter Loss", "Turbine Back Pressure"):
        if d[s].notna().any():
            first, held = ok[s].iloc[: len(ok) // 2].mean(), ok[s].iloc[len(ok) // 2 :].mean()
            out.append(
                f"{path.stem:28s}{s:24s}normal {first:7.0f} Pa   held back {100 * (held / first - 1):+5.0f}%   "
                f"last third of fault {100 * (bad[s].iloc[-len(bad) // 3 :].mean() / first - 1):+6.0f}%"
            )
(ROOT / "experiments/marine_followup.txt").write_text("\n".join(out), encoding="utf8")
print("\n".join(out))
