"""Questions that reviewers asked and that had no number yet. All on data seen before, so nothing here is a new test. Writes small_checks.txt"""

import sqlite3
import sys
import time
import tracemalloc
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, "experiments")
sys.path.insert(0, "src")
from noxprint.fast import rolling_median

out = []


def say(*t):
    return (out.append(" ".join(map(str, t))), print(*t))


g = np.random.default_rng(0)


def fleet():
    f = pd.read_csv("experiments/fleet_scores.csv").sort_values("score", ascending=False)
    n, r = len(f), f[["score", "repair"]].to_numpy()
    k, top, rest = round(0.05 * n), [], []
    for _ in range(2000):
        s = r[g.integers(n, size=n)]
        s = s[np.argsort(-s[:, 0]), 1]
        top.append(100 * s[:k].mean())
        rest.append(top[-1] / (100 * s.mean()))
    say(
        f"Fleet, top 5% of {n} trucks: {100 * f.repair[:k].mean():.1f}% were repaired, 95% range {np.quantile(top, 0.025):.1f} to {np.quantile(top, 0.975):.1f}%."
    )
    say(
        f"  That is {f.repair[:k].mean() / f.repair.mean():.1f} times the average, range {np.quantile(rest, 0.025):.1f} to {np.quantile(rest, 0.975):.1f}."
    )


def cylinders():
    say("\nShip, change of each cylinder against the other five, 2023 to 2024 and 2024 to 2025 in deg C.")
    say("  Whole weeks were drawn again 2,000 times, because neighbouring rounds repeat each other.")
    import ship_test as ship

    c, (_, d) = ship.CYL, ship.main_engine()
    gap = ship.against_others(d).assign(year=d.year, week=d.when.dt.strftime("%G-%V"))
    gap = gap.dropna()
    for a, b in ((2023, 2024), (2024, 2025)):
        weeks = {y: [w[c].to_numpy() for _, w in gap[gap.year == y].groupby("week")] for y in (a, b)}

        def med(y):
            return np.median(
                np.concatenate([weeks[y][i] for i in g.integers(len(weeks[y]), size=len(weeks[y]))]), axis=0
            )

        B = np.array([med(b) - med(a) for _ in range(2000)])
        real = np.median(np.concatenate(weeks[b]), 0) - np.median(np.concatenate(weeks[a]), 0)
        low, high = np.quantile(B, [0.025, 0.975], axis=0)
        say(
            f"  {a} to {b} ({len(weeks[a])} and {len(weeks[b])} weeks): "
            + ", ".join(f"cyl {i + 1} {real[i]:+.0f} ({low[i]:+.0f} to {high[i]:+.0f})" for i in range(6))
        )


def sql():
    db = sqlite3.connect(":memory:")
    n = 400_000
    pd.DataFrame({"engine": g.integers(0, 50, n), "hour": np.arange(n), "gap": g.normal(size=n)}).to_sql(
        "rounds", db, index=False
    )
    q = "SELECT hour, gap FROM rounds WHERE engine = 7 ORDER BY hour"
    say(f"\nSQL, {n:,} invented rows, one engine in order of time:")
    for words in ("without an index", "with an index on (engine, hour)"):
        if "with an" in words:
            db.execute("CREATE INDEX i ON rounds (engine, hour)")
        t = min(_time(lambda: db.execute(q).fetchall()) for _ in range(5))
        say(f"  {words}: {1000 * t:.1f} ms, plan: {'; '.join(r[3] for r in db.execute('EXPLAIN QUERY PLAN ' + q))}")


def _time(f):
    t = time.perf_counter()
    f()
    return time.perf_counter() - t


def _check(path):
    from noxprint import analyse

    return analyse.analyse(pd.read_parquet(path), analyse.load_model())["status"]


def pool():
    import glob

    files = sorted(glob.glob("data/cache/sealed/*.parquet"))[:32]
    _check(files[0])
    a = _time(lambda: [_check(f) for f in files])
    b = _time(lambda: list(_pool(files)))
    say(f"\nFolder check of {len(files)} trips: one process {a:.1f} s, four processes {b:.1f} s with their start-up.")


def _pool(files):
    with ProcessPoolExecutor(4) as p:
        yield from p.map(_check, files)


def memory():
    n, w = 180_000, 301
    tracemalloc.start()
    rolling_median(list(map(float, range(n))), w)  # rising values: old entries stay deep in the heap
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    say(
        f"\nRolling median, worst case of {n:,} rising values, window {w}: peak {peak / 1e6:.0f} MB, of which {n * 8 / 1e6:.1f} MB is the list of answers."
    )


if __name__ == "__main__":
    for f in (fleet, cylinders, sql, pool, memory):
        f()
    open("experiments/small_checks.txt", "w", encoding="utf-8").write("\n".join(out) + "\n")
