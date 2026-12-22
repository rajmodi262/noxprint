"""The range of engines that the frozen model has seen. The app warns when an own file lies outside. Writes training_range.txt"""

import glob
import os
import sys

import pandas as pd

sys.path.insert(0, "experiments")
sys.path.insert(0, "src")
from noxprint import features


def values(files):
    rows = {}
    for truck, part in files.items():
        d = pd.concat([pd.read_parquet(f) for f in part], ignore_index=True)
        w = features.window_table(d)
        if len(w):
            on = d.co2_gs > 1
            rows[truck] = {"NOx per CO2": w.ratio.median(), "exhaust temperature": d.exhaust_c[on].median(), "CO2 flow": d.co2_gs[on].median()}  # fmt: skip
    return pd.DataFrame(rows).T


def groups(*years):
    g = {}
    for f in (f for y in years for f in sorted(glob.glob(f"data/cache/{y}/*.parquet"))):
        g.setdefault(os.path.basename(f).split("__")[0], []).append(f)
    return g


trained = set(pd.read_parquet("data/cache/train.parquet", columns=["truck"]).truck)
A = values({k: v for k, v in groups(2016, 2018).items() if k in trained})
B = values(groups("sealed"))
low, high = A.min() / 1.5, A.max() * 1.5  # with some room, because 73 trucks do not show the true ends
out = (B < low) | (B > high)
near = (B < A.min()) | (B > A.max())
text = f"{len(A)} training trucks, middle value of each\n{A.agg(['min', 'median', 'max']).round(2).to_string()}\n\nSealed trucks outside this range: {int(near.any(axis=1).sum())} of {len(B)}. Outside with 1.5 times more room, as the app warns: {int(out.any(axis=1).sum())}\n{pd.DataFrame({'low': low, 'high': high}).round(2).to_string()}"
open("experiments/training_range.txt", "w").write(text + "\n")
print(text)
