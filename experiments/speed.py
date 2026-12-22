"""Times the fast algorithms against the simple ones, in plain Python on both sides so the comparison is fair."""

import glob
import sys
import time
import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from noxprint.fast import rolling_max, rolling_median

x = pd.read_parquet(sorted(glob.glob("data/cache/2018/*.parquet"))[0]).nox_ppm.fillna(0).tolist()[:20000]
N = len(x)


def simple_max(x, n):
    return [max(x[i : i + n]) for i in range(len(x) - n + 1)]


def simple_median(x, n):
    return [sorted(x[i : i + n])[n // 2] for i in range(len(x) - n + 1)]


def t(f, n):
    b = []
    for _ in range(3):
        a = time.perf_counter()
        r = f(x, n)
        b.append(time.perf_counter() - a)
    return min(b) * 1000, r


print(
    f"{N} real readings, best of 3, milliseconds\nwindow  max simple  max queue  times   median simple  median heaps  times"
)
for n in (31, 301, 1801):
    (a, p), (b, q), (c, r), (d, s) = t(simple_max, n), t(rolling_max, n), t(simple_median, n), t(rolling_median, n)
    assert p == q and np.allclose(r, s)
    print(f"{n:6d}{a:11.0f}{b:11.1f}{a / b:7.1f}{c:16.0f}{d:14.1f}{c / d:7.1f}")
