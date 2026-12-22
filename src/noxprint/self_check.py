"""Drives the real window the way a person would and saves pictures: NOxPrint.exe --shots FOLDER [FILE ...]
It checks the 3D window, or the flat one with --simple."""

import time

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from .ship import NAMES
from . import app as UI, scene


def tour(w, log, wait, settle, rest, picture):
    """Visit every place of the 3D window with the real camera flights, click the parts and time the frames."""
    v = w.scene

    def click(p):
        rest(1)  # the camera comes to rest
        x, y, _ = v.screen(p)
        QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, QPointF(x, y).toPoint())

    def speed(name):
        seen = []

        def note():
            return seen.append(time.perf_counter())

        v.frameSwapped.connect(note)
        rest(0.8)
        v.frameSwapped.disconnect(note)
        f = sorted(b - a for a, b in zip(seen, seen[1:]))
        if not f:  # a minimised or covered window is not drawn
            return log.append(f"{name}: speed not measured, the window was hidden")
        log.append(
            f"{name}: {f[len(f) // 2] * 1000:.1f} ms per frame, slow ones {f[int(len(f) * 0.95)] * 1000:.1f} ms, detail level {v.coarse}"
        )

    v.lively = True
    w.visit("engine")
    settle()
    for step in (-1, 1):
        i = v.chosen + step
        click((v.bay_x(i), 1.7, 0))
        settle()
        assert w.trip.currentIndex() == i, "a click on an engine chose the wrong one"
    speed("engine")
    w.xray.click()
    rest(1)
    picture("xray_half")
    wait(lambda: v.opened and v.xray == 1, 10)  # a busy computer draws this more slowly
    picture("xray")
    speed("xray")
    w.inside.click()
    rest(1)
    picture("dive")
    rest(2.2)
    picture("flight")
    speed("flight")
    wait(lambda: not v.was_busy and not w.frames.isActive(), 20)
    for p, fault, size in (((0, 0, 0), 1, 5), ((0, 0, 0), 1, 10), ((2.85, 0.4, 0), 2, 30), ((2.85, 0.4, 0), 3, 0)):
        click(p)
        assert w.fault == fault and (fault == 3 or w.setting()[1] == size), (
            "a click on the exhaust chose the wrong fault"
        )
        rest(1.6)
        picture(f"part{fault}{size}")
        v.cancel()  # no need to wait for the whole replay
        w.stop()
        settle()
    speed("exhaust")
    for k in ("trip", "heat", "card"):
        w.nav[k].click()
        rest(3)
        picture(f"live_{k}")
        speed(k)
        v.cancel()
        w.stop()
        settle()
    w.nav["ship"].click()
    rest(2.5)
    picture("live_ship")
    speed("ship engine")
    for n in ("cooler", "gearbox", "head4"):
        click(v.ship_place(n))
        assert v.ship_part == n and w.head.text() == NAMES[n], "a click on the ship engine chose the wrong part"
        rest(1.5)
        picture(f"ship_{n}")
        w.ship(part="")
        rest(1.5)
    QTest.keyClick(w, Qt.Key_PageDown)
    assert v.ship_part == next(iter(NAMES)) and w.head.text() == NAMES[v.ship_part], "Page Down chose no part"
    QTest.keyClick(w, Qt.Key_PageUp)
    assert not v.ship_part
    w.tests.click()
    rest(0.5)  # the next frame, without the tags of the ship
    picture("ship_tests")
    assert w.head.text() == "Tests with real damage" and "not on this ship" in w.detail.text()
    click(v.ship_place("turbo"))
    assert not w.tests.isChecked() and "second marine engine" in w.detail.text(), (
        "a click on a part did not leave the fault tests"
    )
    w.ship(part="")
    w.tests.click()
    w.years["2023"].click()
    assert not w.tests.isChecked() and "2023" in w.head.text(), "a year did not leave the fault tests"
    w.apart.click()
    rest(2)
    picture("ship_apart")
    speed("ship apart")
    w.apart.click()
    w.years["2025"].click()
    assert w.fault and not w.sim.isVisible(), "real ship data is called simulated"
    assert not w.trip.isVisible() and not w.save_button.isVisible(), "truck controls are shown next to ship data"
    w.visit("lab")
    settle()
    assert w.trip.isVisible() and w.save_button.isVisible()
    v.lively = False


def run(app, w, out, files):
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise FileExistsError("Choose a new or empty folder for lab screenshots.")
    log = []

    def save(widget, name):
        if not widget.grab().save(str(out / name)):
            raise OSError(f"Could not write {name}")
    solid = hasattr(w, "strip")  # the 3D window
    w.autoplay = False
    UI.REPLAY_S = 2  # shorter than for a person, so the check stays quick

    def wait(done, limit=30):
        end = time.monotonic() + limit
        while not done():
            app.processEvents()
            time.sleep(0.002)
            assert time.monotonic() < end, (
                f"timed out: {w.head.text()}, busy {w.busy}, jobs {len(w.jobs)}, replay {w.frames.isActive()}, {vars(w.scene).get('events')}, camera {vars(w.scene).get('was_busy')}"
            )
        app.processEvents()

    def settle():
        wait(lambda: not (w.result is None or w.busy or w.jobs or w.timer.isActive()), 60)
        if solid:
            wait(lambda: w.scene.gl and not (w.scene.events or w.scene.was_busy or w.frames.isActive()))

    def picture(name):
        app.processEvents()
        save(w, f"{name}.png")
        log.append(f"{name}: {w.head.text()} | {w.detail.text()}")

    def shot(name):
        settle()
        picture(name)

    def spot(x, y):
        """Drawing units to a point on the engine picture."""
        return QPointF(x * w.scene.scale, (y + w.scene.top) * w.scene.scale).toPoint()

    def rest(seconds):
        end = time.monotonic() + seconds
        wait(lambda: time.monotonic() > end)

    # A check must not cover the work of the person at this computer. Windows draws a window that is fully off the
    # screen at a third of its speed, so a strip of three pixels stays.
    w.setAttribute(Qt.WA_ShowWithoutActivating)
    w.move(app.primaryScreen().virtualGeometry().right() - 3, 0)
    w.show()
    if solid:
        settle()
        w.scene.lively = False  # first every result, without waiting for the camera
        w.visit("card")
    for t in range(w.trip.count()):
        for f in range(len(UI.FAULTS)):
            w.trip.setCurrentIndex(t)
            w.fault_buttons[f].click()
            shot(f"{t}{f}")

    w.trip.setCurrentIndex(1)
    w.fault_buttons[1].click()
    settle()
    for v in range(3, 31):  # a fast drag: only the last position may be shown
        w.size_slider.setValue(v)
        app.processEvents()
        time.sleep(0.02)
    settle()
    assert w.setting()[1] == 15 and w.size_text.text() == "15 points lost"

    if solid:
        w.visit("lab")
        settle()
    bar, at = (
        (w.strip, lambda h: QPointF(w.strip.x(h) * w.strip.zoom, 72 * w.strip.zoom).toPoint())
        if solid
        else (w.scene, lambda h: spot(w.scene.x(h), scene.GROUND + 4))
    )
    a, b = at(w.scene.fault_h), at(w.scene.r["split_h"] + 1.5)  # drag the fault flag with the mouse
    QTest.mousePress(bar, Qt.LeftButton, Qt.NoModifier, a)
    for k in range(1, 11):
        QTest.mouseMove(bar, a + (b - a) * (k / 10))
        app.processEvents()
        time.sleep(0.02)
    QTest.mouseRelease(bar, Qt.LeftButton, Qt.NoModifier, b)
    shot("dragged")
    assert abs(w.result["fault_h"] - w.result["split_h"] - 1.5) < 0.05, "the flag did not follow the mouse"
    w.start_slider.setValue(w.start_slider.maximum())
    shot("late_start")
    w.size_slider.setValue(3)
    shot("smallest")

    if solid:
        tour(w, log, wait, settle, rest, picture)
    for box, fault in (
        () if solid else ((scene.SENSOR, 2), (scene.SENSOR, 3), (scene.CATALYST, 1))
    ):  # click the parts on the engine
        QTest.mouseClick(w.scene, Qt.LeftButton, Qt.NoModifier, spot(w.scene.tail + box.center().x(), box.center().y()))
        settle()
        assert w.fault == fault, "a click on the engine chose the wrong fault"

    w.time_slider.setValue(1000)
    w.details_button.click()
    shot("details")
    w.pin()
    w.trip.setCurrentIndex((w.trip.currentIndex() + 1) % w.trip.count())
    shot("details_compare")
    assert w.windowTitle().startswith(w.trip.currentText())
    w.pin(False)
    help_ = w.help_window()
    help_.show()
    app.processEvents()
    save(help_, "help.png")
    help_.close()
    w.details_button.click()
    for v in (200, 700, 850):
        w.time_slider.setValue(v)
        picture(f"time{v}")
    w.play_button.click()
    wait(lambda: not w.frames.isActive(), 10)
    assert w.time_slider.value() == 1000, "the replay stopped early"

    for n in range(2):  # the guessing game: one guess, one "show the answer"
        w.hide_button.click()
        settle()
        wait(lambda: not w.frames.isActive(), 10)
        assert w.secret and not w.save_button.isEnabled() and not any(b.isChecked() for b in w.fault_buttons)
        assert not solid or not any(w.nav[k].isEnabled() for k in ("trip", "heat", "card")), (
            "another place would give the answer away"
        )
        picture(f"hidden{n}")
        w.fault_buttons[1].click() if n == 0 else w.hide_button.click()
        picture(f"answer{n}")
        assert not w.secret and "hidden" in w.detail.text()
    w.hide_button.click()
    settle()
    w.trip.setCurrentIndex((w.trip.currentIndex() + 1) % w.trip.count())
    settle()
    assert not w.secret and w.fault == 0, "a hidden fault survived a change of trip"

    w.fault_buttons[2].click()
    settle()
    (out / "report.html").write_text(w.report(), encoding="utf-8")
    size = w.size()
    for wide, high in ((980, 660), (1800, 950), (1000, 1100)):
        w.resize(wide, high)
        wait(lambda: w.zoom and abs(w.zoom - w.scene.scale) < 0.02)
        picture(f"window{wide}")
        for k in ("engine", "trip", "heat", "card", "ship", "lab") if solid else ():
            w.visit(k)
            settle()
            picture(f"{k}{wide}")
        w.details_button.click()
        picture(f"details{wide}")
        w.details_button.click()
    w.resize(size)

    for i, name in enumerate(files):

        def answer():
            d = QApplication.activeModalWidget()
            if isinstance(d, UI.CsvDialog):
                save(d, f"dialog{i}.png")
                d.use()
                log.append(f"dialog{i}: {d.error.text() or 'accepted'}")
                if d.error.text():
                    d.reject()
            elif d:
                log.append(f"message{i}: {d.text()}")
                d.accept()

        QTimer.singleShot(400, answer)
        w.open_path(name)
        shot(f"file{i}")
    log.append("all checks passed")
    (out / "log.txt").write_text("\n".join(log), encoding="utf-8")
