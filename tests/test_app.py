import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import numpy as np

from noxprint.app import reveal
from noxprint.scene import clock, half_width, pieces
from noxprint.world import HERE, SLOT, hill_mesh, print_mesh, ridge_width, samples


def test_trail_grows_with_nox_and_never_goes_negative():
    for biggest in (1, 4, 500, 1e6):
        w = half_width([0, 0.1, biggest / 2, biggest], biggest)
        assert w[0] == 0 and (np.diff(w) > 0).all() and w[-1] < 112  # 112 units reach the road


def test_times_read_like_speech():
    assert [clock(h) for h in (0, 28 / 60, 1, 3 + 7 / 60)] == ["0 min", "28 min", "1 h 00 min", "3 h 07 min"]


def test_trail_breaks_where_driving_is_missing():
    hours = np.array([1, 1.02, 1.04, 2, 2.02])
    assert [list(i) for i in pieces(hours, np.ones(5, bool))] == [[0, 1, 2], [3, 4]]
    assert [list(i) for i in pieces(hours, np.array([1, 0, 1, 0, 0], bool))] == [[0], [2]]
    assert pieces(hours, np.zeros(5, bool)) == []


def test_game_admits_when_noxprint_is_wrong():
    wrong, right, quiet = (
        {"status": "pattern", "kind": "sensor stuck"},
        {"status": "pattern", "kind": "sensor drift"},
        {"status": "none"},
    )
    assert "wrong pattern" in reveal(1, 2, wrong)
    assert "named it correctly" in reveal(2, 2, right)
    assert "raised no alarm" in reveal(None, 2, quiet) and "You said" not in reveal(None, 2, quiet)
    assert "still raised an alarm" in reveal(0, 0, right)


HOURS, TIMES, HIT = np.array([0, 0.04, 0.08, 1, 1.04]), np.array([1, 2, 3, 4, 8.0]), np.array([0, 0, 0, 0, 1], bool)


def test_3d_never_draws_a_gap_as_a_reading():
    v, bad, ok = samples(HOURS, TIMES, HIT, np.array([0, 0.02, 0.5, 1.04]))
    assert (
        list(ok) == [True, True, False, True]
        and np.allclose(v, [1, 1.5, 0, 8])
        and list(bad) == [False, False, False, True]
    )


def test_mountain_crest_is_the_reading():
    m = hill_mesh(HOURS, TIMES, HIT)
    crest = m[np.abs(m[:, 2]) < 1e-9]
    assert (
        np.isfinite(m).all() and abs(crest[:, 1].max() - 0.42 * np.log2(9)) < 1e-6
    )  # the largest reading, 8 times usual
    gap = m[(m[:, 3] > 0.2) & (m[:, 3] < 0.9)]
    assert gap[:, 1].max() <= 0.02 and not gap[:, 4].any()


def test_print_ridge_grows_with_nox():
    w = ridge_width([0, 1, 4, 16])
    p = print_mesh(HOURS, TIMES, HIT)
    assert (np.diff(w) >= 0).all() and w[-1] > w[1] and np.isfinite(p).all() and p[-1, 8] == 1 and p[0, 8] == 0


def test_every_shader_input_has_a_slot():
    import re

    for part in (HERE / "shaders.glsl").read_text(encoding="utf-8").split("//// ")[1:]:
        if part.split("\n", 1)[0].endswith("vertex"):
            names = {n.strip() for line in re.findall(r"^in \w+ ([^;]+);", part, re.M) for n in line.split(",")}
            assert names <= set(SLOT), names
