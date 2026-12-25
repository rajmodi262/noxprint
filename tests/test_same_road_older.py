"""experiments/same_road_older.py: the correction halves a pure road effect, and the rules notice a useless one."""

import sys

sys.path.insert(0, "experiments")
from same_road import Road, gaps  # noqa: E402
from same_road_older import corrected, judge  # noqa: E402
from test_same_road import trucks  # noqa: E402


def test_half_of_the_road_is_removed():
    new = trucks(12, 2)
    new["raw"], new["score"] = new.y, corrected(Road().fit(trucks(20, 1)), new)
    heat = "cool / hot exhaust"
    left = gaps(new, "score")[0][heat].median() / gaps(new, "raw")[0][heat].median()
    assert 0.4 < left < 0.6
    assert all(ok for ok, _ in judge(new)[0].values())


def test_no_change_fails():
    new = trucks(12, 3)
    new["raw"] = new["score"] = new.y
    rules = judge(new)[0]
    assert not rules["O1"][0] and not rules["O2"][0]
