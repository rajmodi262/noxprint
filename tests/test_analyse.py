import numpy as np
import pandas as pd
import pytest

from noxprint import analyse
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_features import trip  # noqa: E402


@pytest.fixture(scope="module")
def model():
    return analyse.load_model()


def test_short_trip_is_refused_not_judged(model):
    assert analyse.analyse(trip(3000), model)["status"] == "short"


def test_stuck_sensor_is_named_and_marked_simulated(model):
    r = analyse.analyse(trip(14000), model, "sensor stuck")
    assert r["status"] == "pattern" and r["kind"] == "sensor stuck" and r["simulated"] and r["first_h"] > r["split_h"]


def test_unchanged_trip_raises_nothing(model):
    r = analyse.analyse(trip(14000), model)
    assert r["status"] == "none" and not r["simulated"] and "advice" not in r


def test_fault_can_start_later_and_changes_nothing_before(model):
    d = trip(20000)
    a, b = analyse.analyse(d, model), analyse.analyse(d, model, "sensor stuck", 0, 60)
    before = b["now_h"] < b["fault_h"]
    assert b["fault_h"] == pytest.approx(b["split_h"] + 1) and before.any()
    assert np.allclose(a["now_ratio"][: before.sum()], b["now_ratio"][before])
    assert b["after_fault_h"] > b["fault_h"]


def test_a_stuck_alarm_near_zero_admits_a_clean_engine(model):
    d = trip(14000)
    half = len(d) // 2
    d.loc[half:, ["nox_ppm", "nox_gs"]] = 0.0  # the readings fall to zero and stay there
    near, far = analyse.analyse(d, model), analyse.analyse(trip(14000), model, "sensor stuck")
    assert near["kind"] == "sensor stuck" and "clean engine" in near["why"] and "doubt" not in far


def test_an_engine_that_is_worse_than_others_all_day_is_reported(model):
    """The within-trip check cannot see a catalyst that was weak from the first minute."""
    from noxprint.app import peer_words, words

    d = trip(14000)
    d["exhaust_c"] = 275.0 + 10 * np.sin(np.arange(len(d)) / 200)
    d["nox_gs"] = d.co2_gs * 0.0002 * (1 + 0.1 * np.sin(np.arange(len(d)) / 50))
    good = analyse.analyse(d, model)
    d["nox_gs"] *= 8
    bad = analyse.analyse(d, model)
    assert good["peer"] == pytest.approx(0.2, abs=0.01) and "inside the usual range" in peer_words(good)
    assert bad["status"] == "none" and "high NOx" in words(bad)[0] and "more than 95% of 146" in peer_words(bad)
    d["exhaust_c"] = 220.0 + 10 * np.sin(np.arange(len(d)) / 200)
    assert analyse.peer_level(d) is None


def test_a_second_pattern_is_named_only_when_the_first_is_not_clear(model):
    from noxprint.app import words

    d = pd.read_parquet(analyse.HOME / "samples/Engine D.parquet")
    unsure, sure = analyse.analyse(d, model, "sensor drift", 30), analyse.analyse(d, model, "sensor stuck")
    assert (unsure["kind"], unsure["second"]) == ("less NOx removed", "sensor drift")
    assert "It could also be" in words(unsure)[1]
    assert sure["second"] is None and "It could also be" not in words(sure)[1]


def test_the_frozen_files_are_unchanged():
    """The sealed test belongs to exactly these bytes."""
    import hashlib
    import json

    root = analyse.HOME
    for name, mark in json.loads((root / "models/frozen.json").read_text(encoding="utf-8"))["sha256"].items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest().startswith(mark), name
