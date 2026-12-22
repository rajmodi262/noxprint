"""Do impossible exhaust temperatures (above 650 C) change any result? Same check with those seconds removed."""

import pathlib
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from noxprint import analyse as A

model, rows = A.load_model(), []
files = {p.stem.split("__")[-1]: p for p in pathlib.Path("data").rglob("*.parquet")}
for t in pd.read_csv("experiments/data_audit.csv").query("exhaust_max > 650").test:
    p = files.get(str(t))
    if p is None:
        print("no file for", t)
        continue
    d = pd.read_parquet(p)
    hot = d.exhaust_c > 650
    clean = d.copy()
    clean.loc[hot, "exhaust_c"] = np.nan
    a, b = A.analyse(d, model), A.analyse(clean, model)
    rows.append(
        (
            t,
            int(hot.sum()),
            int((hot & (d.regen != 1) & (d.cold != 1) & (d.zero_check != 1)).sum()),
            d.exhaust_c.max(),
            a["status"],
            b["status"],
            a.get("share", 0),
            b.get("share", 0),
        )
    )
r = pd.DataFrame(
    rows, columns="trip hot_seconds hot_and_judged max_c result_now result_without flagged_now flagged_without".split()
)
print(r.round(3).to_string(index=False))
print("\nResults that change:", int((r.result_now != r.result_without).sum()), "of", len(r))
