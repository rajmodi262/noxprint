"""Find the same recording saved under two truck names. EPA's 2019 sheet for truck 229 repeats truck 228."""

import glob
import pandas as pd

R = {
    p[11:]: tuple(pd.read_parquet(p, columns=["co2_gs", "nox_gs"]).sum().round(1))
    for p in sorted(glob.glob("data/cache/*/*.parquet"))
}
s = pd.Series(R)
s = s[s.duplicated(keep=False)]
print(s.to_string() if len(s) else "no repeated recordings")
print(len(R), "recordings checked")
