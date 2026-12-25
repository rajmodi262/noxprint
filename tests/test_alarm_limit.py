"""experiments/alarm_limit.py: an alarm needs flagged checks in one unbroken run."""

import sys

sys.path.insert(0, "experiments")
from alarm_limit import longest  # noqa: E402


def test_longest_run():
    assert longest([]) == longest([False]) == 0
    assert longest([True, True, False, True]) == 2
    assert longest([False, True, True, True]) == 3
