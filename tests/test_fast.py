import numpy as np
import pytest

from noxprint.fast import rolling_max, rolling_median


@pytest.mark.parametrize("n", [1, 2, 3, 30, 301])
@pytest.mark.parametrize("kind", ["random", "ties", "rising", "falling"])
def test_same_answer_as_sorting_every_window(n, kind):
    r = np.random.default_rng(n)
    x = {
        "random": r.normal(size=900),
        "ties": r.integers(0, 4, 900).astype(float),
        "rising": np.arange(900.0),
        "falling": -np.arange(900.0),
    }[kind].tolist()
    w = np.lib.stride_tricks.sliding_window_view(x, n)
    assert rolling_max(x, n) == w.max(axis=1).tolist()
    assert np.allclose(rolling_median(x, n), np.median(w, axis=1))


def test_shorter_than_window_gives_nothing():
    assert rolling_max([1, 2], 3) == [] and rolling_median([1, 2], 3) == []


def test_an_impossible_window_is_refused():
    for f in (rolling_max, rolling_median):
        with pytest.raises(ValueError):
            f([1, 2], 0)
        assert f([1, 2], 3) == [] and f([], 1) == []
