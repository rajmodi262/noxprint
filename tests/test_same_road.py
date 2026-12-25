"""experiments/same_road.py on made-up trucks: the road goes, the truck's own level stays."""

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "experiments")
from same_road import FULL, Road, gaps  # noqa: E402


def trucks(n, seed, level=0.5, bend=1.0):
    rng = np.random.default_rng(seed)
    parts = []
    for i in range(n):
        d = pd.DataFrame(rng.normal(size=(200, len(FULL))), columns=FULL)
        own = rng.normal(0, level)
        y = own - bend * np.tanh(d.exhaust_10) + rng.normal(0, 0.1, 200)
        parts.append(d.assign(y=y, own=own, file=f"{seed}-{i}", family=str(i % 4)))
    return pd.concat(parts, ignore_index=True)


def test_road_goes_and_level_stays():
    new = trucks(12, 2)
    new["raw"], new["score"] = new.y, Road().fit(trucks(20, 1)).remove(new)
    heat = "cool / hot exhaust"
    assert gaps(new, "score")[0][heat].median() < 0.2 * gaps(new, "raw")[0][heat].median()
    left = new.groupby("file").score.median() - new.groupby("file").own.first()
    assert left.std() < 0.05


def test_nothing_to_remove_changes_little():
    new = trucks(12, 3, bend=0)
    left = Road().fit(trucks(20, 4, bend=0)).remove(new)
    assert (left - new.y).abs().median() < 0.05


def test_missing_signal_is_allowed():
    new = trucks(2, 5)
    new["power"] = np.nan
    assert np.isfinite(Road().fit(trucks(8, 6)).remove(new)).all()
