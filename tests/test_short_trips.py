"""experiments/short_trips.py: the rules count recordings, not checks."""

import sys

import pandas as pd

sys.path.insert(0, "experiments")
from short_trips import SHORT, rules  # noqa: E402


def frame(name, healthy, faulty):
    """Two checks for each recording. The first is quiet, the second decides."""
    rows = [("healthy", 0.0, i, x) for i, x in enumerate(healthy)]
    rows += [("less NOx removed", 10.0, i, x) for i, x in enumerate(faulty)]
    return pd.DataFrame([(k, s, i, v) for k, s, i, x in rows for v in (0, x)], columns=["kind", "size", "file", name])


def test_rules():
    lines = {"A": 0.5, SHORT: 0.5}
    long = frame("A", [1] + [0] * 9, [1] * 10)
    assert [r[1] for r in rules(long, frame(SHORT, [0] * 10, [1] * 7 + [0] * 3), 26, lines)] == [True, True, True]
    assert [r[1] for r in rules(long, frame(SHORT, [1, 1] + [0] * 8, [1] * 6 + [0] * 4), 27, lines)] == [False] * 3
