"""The flat window, driven without a screen."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import time

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from noxprint import app as UI
from noxprint import listen


@pytest.fixture(scope="module")
def window():
    app = QApplication.instance() or QApplication([])
    w = UI.Window()
    w.autoplay = False
    w.show()

    def settle():
        end = time.monotonic() + 30
        while w.result is None or w.busy or w.jobs or w.timer.isActive():
            app.processEvents()
            time.sleep(0.005)
            assert time.monotonic() < end

    settle()
    w.settle = settle
    return w


def test_title_names_the_trip_and_the_result_can_be_copied(window):
    assert window.windowTitle() == f"{window.trip.currentText()} - NOxPrint {UI.VERSION}"
    window.copy_text()
    assert QApplication.clipboard().text().startswith(window.trip.currentText())
    assert [a.text() for a in window.right_menu().actions() if a.isEnabled()][0] == "Copy the result as text"


def test_a_kept_line_stays_for_the_next_engine(window):
    def names():
        return [s.name() for s in window.line.chart().series()]

    window.pin()
    first = window.trip.currentText()
    window.trip.setCurrentIndex(1)
    window.settle()
    assert f"Kept: {first}" in names()
    window.pin(False)
    assert not any(n.startswith("Kept") for n in names())


def test_the_game_counts(window):
    window.right = window.asked = 0
    for right in (True, False):
        window.hide_fault()
        window.settle()
        window.pick(window.fault if right else (window.fault + 1) % 4)
    assert (window.right, window.asked) == (1, 2) and "1 of 2 right" in window.told


def test_help_has_a_page_for_each_heading(window):
    tabs = window.help_window().findChild(UI.QTabWidget)
    assert tabs.count() == UI.HELP.count("<h2>") and tabs.tabText(0) == "What this is for"


def test_the_window_can_close_while_a_folder_is_checked(window, tmp_path):
    for n in range(30):
        (tmp_path / f"{n}.csv").write_bytes((UI.analyse.HOME / "samples/example.csv").read_bytes())
    window.check_folder(tmp_path)
    while not window.open_button.text().startswith("Stop 2"):
        QApplication.processEvents()
    assert window.open_button.menu() is None
    window.close()
    window.settle()
    assert len(next(tmp_path.glob("NOxPrint results*.csv")).read_text(encoding="utf-8-sig").splitlines()) < 30


def test_the_tone_rises_with_nox():
    def count(x):
        return int((np.diff(np.sign(x.astype(float))) != 0).sum())

    low, high = listen.tone([1, 1], [False, False]), listen.tone([2, 2], [False, False])
    assert abs(count(high) / count(low) - 2) < 0.1 and abs(low).max() < 32767
