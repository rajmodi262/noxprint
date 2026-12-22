from noxprint import ship


def test_gaps_are_consistent_and_moves_are_marked():
    for y in ship.YEARS:
        assert (
            len(ship.gaps(y)) == 6 and abs(sum(v for v, _ in ship.gaps(y))) < 12
        )  # hotter and cooler cylinders balance, apart from rounding and medians
    assert not any(m for _, m in ship.gaps(ship.YEARS[0]))
    assert [k + 1 for k, (_, m) in enumerate(ship.gaps("2025")) if m] == [1, 4, 6]


def test_every_part_has_a_model_and_a_story():
    import numpy as np

    with np.load(ship.HERE / "ship3d.npz") as m:
        assert set(ship.NAMES) | set(ship.AWAY) | set(ship.SHELL) | set(ship.INSIDE) <= set(m.files)
        assert all(m[n + "_order"].max() < len(m[n]) for n in m.files if not n.endswith("_order"))
    for y in ship.YEARS:
        for n in ("", *ship.NAMES):
            head, text = ship.story(n, y)
            assert head and text and "healthy" not in text.lower()


def test_shown_tests_match_the_saved_results_and_tell_the_fails():
    def result(n):
        return (ship.HERE.parents[1] / f"experiments/{n}.txt").read_text(encoding="utf8")

    t = ship.DATA["tests"]
    f, s, n = t["second"]
    assert f"cylinder 3  {t['injector'][0]}/{t['injector'][1]}  PASS" in result("injector_result")
    for line in (f"alarm  {f}/{n}", f"named        {s}/{n}  FAIL", f"named         {t['second_fault']}/{n}  FAIL"):
        assert line in result("unseen_engine_result")
    assert "not on this ship" in ship.tests()[1] and ship.tests()[1].count("failed") == 2
    assert (
        "second marine engine" in ship.story("turbo", "2025")[1]
        and "blocked injector" in ship.story("head3", "2025")[1]
    )
