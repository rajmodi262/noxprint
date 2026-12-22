"""The 3D window. Checking, files and reports are the same as in app.py; only the view and the layout differ."""

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPixmap
from PySide6.QtWidgets import QPushButton, QWidget

from . import app as UI
from .art import face
from .scene import clock
from .ship import NAMES, YEARS, story, tests
from .world import World, clamp, steady, works  # noqa: F401  app.py asks `works`

PLACES = {
    "engine": "Engine",
    "lab": "Exhaust",
    "trip": "Mountains",
    "heat": "Heat",
    "card": "Report card",
    "ship": "Ship engine",
}


class Flat(QPushButton):
    """A plain text button with the same makers as the drawn dashboard buttons."""

    def __init__(self, words, icon=None):
        super().__init__(words)
        self.progress, self.running = 1, False
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("main" if icon is None else "tab")

    def update(self):
        """The replay asks for this on every frame, but only the drawn buttons show progress."""


class Timeline(QWidget):
    """The trip from start to end. Click or drag to move through it, drag the yellow flag to move the fault."""

    moved, fault_moved = Signal(float), Signal(float)

    def __init__(self, view, parent):
        super().__init__(parent)
        self.view, self.flag, self.zoom, self.drawn, self.of, self.kept, self.dot = view, False, 1, None, None, (), 0
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Trip timeline")

    def x(self, h):
        return 8 + h / max(self.view.end, 0.01) * (self.width() / self.zoom - 16)

    def hour(self, x):
        return clamp((x / self.zoom - 8) / (self.width() / self.zoom - 16)) * self.view.end

    def mousePressEvent(self, e):
        v = self.view
        self.flag = (
            v.fault_h is not None
            and not v.secret
            and abs(e.position().x() / self.zoom - self.x(v.fault_h)) < 50
            and e.position().y() / self.zoom > 44
        )
        self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        if self.view.end:
            (self.fault_moved if self.flag else self.moved).emit(self.hour(e.position().x()))

    def keyPressEvent(self, e):
        step = {Qt.Key_Left: -0.02, Qt.Key_Right: 0.02, Qt.Key_Home: -1, Qt.Key_End: 1}.get(e.key())
        if step and self.view.end:
            self.moved.emit(clamp(self.view.t / self.view.end + step) * self.view.end)
        else:
            super().keyPressEvent(e)

    def bars(self, seen):
        """The whole timeline without the dot, with readings faint if not `seen` yet. Drawn once for each result: repainting it on every frame made the picture stutter."""
        v, ratio = self.view, self.devicePixelRatioF()
        key = (v.fault_h, v.secret, self.size(), self.zoom, ratio)
        if key != self.drawn or self.of is not v.r:
            self.drawn, self.of, self.kept = key, v.r, []
            per = min(7, 24 / UI.np.log2(1 + v.big))
            bar = max(1, (self.width() / self.zoom - 16) / v.end / 60 * 0.62)
            for faint in (True, False):
                m = QPixmap(self.size() * ratio)
                m.setDevicePixelRatio(ratio)
                m.fill(Qt.transparent)
                p = QPainter(m)
                p.setRenderHint(QPainter.Antialiasing)
                p.scale(self.zoom, self.zoom)
                p.fillRect(QRectF(8, 33.5, self.width() / self.zoom - 16, 1), QColor(255, 255, 255, 48))
                for h, t, hit in zip(v.hours, v.times, v.hit):
                    c = QColor("#ff5a38" if hit and not v.secret and not faint else "#cfeef4")
                    c.setAlphaF(0.28 if faint else 1)
                    half = max(1.2, float(UI.np.log2(1 + t)) * per)
                    p.fillRect(QRectF(self.x(h) - bar / 2, 34 - half, bar, 2 * half), c)
                self.marks(p)
                p.end()
                self.kept.append(m)
        return self.kept[seen]

    def marks(self, p):
        v, w = self.view, self.width() / self.zoom
        fault = v.fault_h if not v.secret else None
        split = v.r["split_h"]

        def words(text, x, colour="#c4d3d8", bold=False):
            f = face(14, bold)
            wide = QFontMetricsF(f).horizontalAdvance(text)
            p.setFont(f)
            p.setPen(QColor(colour))
            p.drawText(QRectF(clamp(x - wide / 2, 0, w - wide), 62, wide + 2, 20), Qt.AlignVCenter, text)

        def free(x, room):
            return (fault is None or abs(x - self.x(fault)) > 50 + room) and abs(x - self.x(split)) > 52 + room

        step = next(k for k in (0.5, 1, 2, 5, 10, 1e9) if self.x(k) - self.x(0) > 60)
        for k in UI.np.arange(0, v.end, step):
            if free(self.x(k), 20):
                words(f"{k:g} h", self.x(k))
        p.fillRect(QRectF(self.x(split) - 1, 6, 2, 56), QColor("white"))
        if fault is None or abs(self.x(fault) - self.x(split)) > 105:
            words("checking starts", self.x(split), "white")
        if fault is not None:
            x = self.x(fault)
            p.fillRect(QRectF(x - 1.5, 4, 3, 58), QColor("#ffc24a"))
            p.setBrush(QColor("#ffc24a"))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(x - 48, 60, 96, 23), 11, 11)
            words("Fault starts", x, "#2a1a00", True)

    def follow(self):
        """Repaint only where the dot was and is."""
        if not self.view.end:
            return self.update()
        x = self.x(self.view.t) * self.zoom
        a, b = sorted((x, self.dot))
        self.dot, r = x, 10 * self.zoom
        self.update(int(a - r), int(24 * self.zoom), int(b - a + 2 * r) + 2, int(20 * self.zoom) + 2)

    def paintEvent(self, _):
        v, p, s = self.view, QPainter(self), self.zoom
        p.setRenderHint(QPainter.Antialiasing)
        if v.end:
            now = self.x(v.t) * s
            for seen, area in (
                (True, QRectF(0, 0, now, self.height())),
                (False, QRectF(now, 0, self.width() - now, self.height())),
            ):
                p.setClipRect(area)
                p.drawPixmap(0, 0, self.bars(seen))
            p.setClipping(False)
            p.setBrush(QColor("white"))
            p.setPen(QColor("#071b26"))
            p.drawEllipse(QRectF(now - 7 * s, 27 * s, 14 * s, 14 * s))
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(QColor("white"))
            p.drawRoundedRect(QRectF(1, 1, self.width() - 2, 82 * s), 4, 4)


class Window3D(UI.Window):
    View, Button = World, Flat

    def extras(self):
        self.scene.lively, self.autoplay, self.then, self.opened = self.lively, False, "", False
        self.nav = {k: QPushButton(t, self.scene) for k, t in PLACES.items()}
        self.inside = Flat("Follow the exhaust")
        self.inside.setParent(self.scene)
        self.inside.clicked.connect(lambda: self.visit("lab"))
        self.xray = Flat("See the pistons", 0)
        self.xray.setParent(self.scene)
        self.xray.setCheckable(True)
        self.xray.clicked.connect(self.scene.open_engine)
        self.scene.looked.connect(self.xray.setChecked)
        self.strip = Timeline(self.scene, self.scene)
        self.years = {y: Flat(y, 0) for y in YEARS}
        self.apart = Flat("Take it apart", 0)
        self.apart.setCheckable(True)
        self.apart.toggled.connect(lambda on: self.ship(apart=on))
        self.tests = Flat("Fault tests", 0)
        self.tests.setCheckable(True)
        self.tests.clicked.connect(lambda on: self.ship(part="" if on else None))
        for y, b in self.years.items():
            b.setCheckable(True)
            b.clicked.connect(lambda _, y=y: (self.tests.setChecked(False), self.ship(year=y)))
        for b in (*self.years.values(), self.apart, self.tests):
            b.setParent(self.scene)
            b.hide()
        self.scene.ship_picked.connect(
            lambda n: self.tests.setChecked(False) or self.ship(part="" if n == self.scene.ship_part else n)
        )
        for k, b in self.nav.items():
            b.setCheckable(True)
            b.clicked.connect(lambda _, k=k: self.visit(k))
        self.strip.moved.connect(self.seek)
        self.strip.fault_moved.connect(self.move_fault)
        self.time_slider.hide()
        self.lab_hint.setText("")
        self.frames.timeout.disconnect()
        self.scene.ticked.connect(
            lambda: self.frames.isActive() and self.frame()
        )  # the replay keeps step with the picture
        self.scene.part.disconnect()
        self.scene.part.connect(self.hit)
        self.scene.picked.connect(self.trip.setCurrentIndex)
        self.scene.busy.connect(self.step_aside)
        self.details_button.toggled.connect(lambda on: setattr(self.scene, "quiet", on))
        self.arrange()

    # ---------- places
    def visit(self, where):
        for k, b in self.nav.items():
            b.setChecked(k == where)
        if where == self.scene.at and not self.scene.next_place and self.scene.dive is None:
            return
        was = self.scene.at
        self.stop()
        self.details_button.setChecked(False)
        if where != "lab" or was != "engine":
            self.to_end()

        def arrived():
            self.arrange()
            self.tell_if_ready()
            if where == "trip":
                self.scene.later(2.6, self.play_if_ready)
            if where == "lab" and was == "engine":
                self.play_if_ready()

        self.scene.go(where, arrived)

    def keyPressEvent(self, e):
        """Page Up and Page Down choose the parts of the ship engine without a mouse."""
        step = {Qt.Key_PageDown: 1, Qt.Key_PageUp: -1}.get(e.key())
        if not step or self.scene.at != "ship":
            return super().keyPressEvent(e)
        names = ["", *NAMES]
        self.scene.ship_picked.emit(names[(names.index(self.scene.ship_part) + step) % len(names)])

    def ship(self, year=None, part=None, apart=None):
        """Change what the ship engine room shows."""
        s = self.scene
        s.ship_year = year or s.ship_year
        if part is not None:
            s.ship_part = part
        if apart is not None:
            s.ship_apart = apart
        for y, b in self.years.items():
            b.setChecked(y == s.ship_year)
        self.tell()

    def to_end(self):
        self.time_slider.setValue(1000)

    def play_if_ready(self):
        if self.play_button.isEnabled() and not self.frames.isActive():
            self.play()

    def tell_if_ready(self):
        if self.result:
            self.tell()

    def step_aside(self, busy):
        self.say.setVisible(not busy)
        self.inside.setVisible(not busy and self.scene.at == "engine")
        self.xray.setVisible(not busy and self.scene.at in ("engine", "ship"))
        self.own.setVisible(not busy and self.scene.at != "ship" and self.trips[self.trip.currentIndex()][2])

    def arrange(self):
        """Show the controls that fit the place."""
        at = self.scene.at
        drive = at in ("lab", "trip")
        self.slow = 1.6 if at == "trip" else 1.15
        for k, b in self.nav.items():
            b.setChecked(k == at)
        self.strip.setVisible(drive)
        self.play_button.setVisible(drive)
        self.inside.setVisible(at == "engine")
        self.xray.setVisible(at in ("engine", "ship"))
        self.hide_button.setVisible(drive)
        ship = at == "ship"
        for b in self.fault_buttons:
            b.setVisible(at not in ("engine", "ship"))
        for b in (*self.years.values(), self.apart, self.tests):
            b.setVisible(ship)
        for b in (self.trip, self.save_button, self.details_button):
            b.setVisible(not ship)  # they belong to the truck recordings
        for y, b in self.years.items():
            b.setChecked(y == self.scene.ship_year)
        self.show_controls()
        if self.zoom:
            self.place()

    def show_controls(self):
        super().show_controls()
        s = self.scene
        s.kind = 0 if self.secret else self.fault
        s.points = self.setting()[1]
        if s.at == "ship":
            self.sim.hide()  # the ship data is real
        self.lab_hint.hide()
        hall = s.at in ("engine", "ship")
        if hall:
            for w in (*self.size_part, *self.start_part):
                w.hide()
        self.strip.update()

    # ---------- controls
    def seek(self, h):
        self.stop()
        self.scene.cancel()
        self.time_slider.setValue(round(h / self.scene.end * 1000))

    def move_fault(self, h):
        self.start_slider.setValue(round((h - self.scene.r["split_h"]) * 60))

    def hit(self, part):
        """A click on the model. Each click on the catalyst breaks more of it."""
        more = next((k for k in (10, 20, 30) if self.fault == 1 and k > self.size_slider.value()), 10)
        self.pick(*((1, more) if part == "catalyst" else (3 if self.fault == 2 else 2,)))

    def pick(self, i, size=None):
        at = self.scene.at
        if self.secret:
            return super().pick(i)
        self.scene.cancel()
        self.scene.file_at = None
        self.then = "break" if at == "lab" and i else "drive" if at in ("lab", "trip") else ""
        if self.then == "break":
            self.scene.look_close("catalyst" if i == 1 else "sensor")
        self.set_fault(i, size)

    def new_trip(self, *_):
        self.secret = False
        self.scene.clean = None
        self.scene.chosen = self.trip.currentIndex()
        self.then = ""
        self.set_fault(0)

    def add_trips(self, trips):
        self.scene.clean = None
        super().add_trips(trips)
        self.scene.names = [t[0] for t in self.trips]
        self.scene.chosen = self.trip.currentIndex()
        if self.opened:
            self.scene.open_file()
            self.arrange()
            self.then = "file"
        self.opened = True

    def hide_fault(self):
        if not self.secret:
            self.scene.events.clear()
            self.then = ""
            self.scene.file_at = None
            if self.scene.at != "lab" or self.scene.next_place:
                self.scene.land("lab")  # also ends a journey to a place that shows the answer
            self.scene.close_up = ""
        super().hide_fault()
        self.arrange()

    def start(self, *_):
        super().start()
        self.scene.points = self.setting()[1]
        self.strip.update()

    def ready(self, on):
        super().ready(on)
        open_ = on and not self.secret and self.result["status"] != "short"
        for k in ("trip", "heat", "card"):
            self.nav[k].setEnabled(open_)
        self.strip.setEnabled(
            not on or self.result["status"] != "short"
        )  # it stays on during a check, so a drag is not cut off

    def show_result(self, r):
        super().show_result(r)
        self.strip.update()
        then, self.then = self.then, ""
        if r["status"] == "short":
            if self.scene.at in ("trip", "heat", "card"):
                self.scene.land("lab")
                self.arrange()
            return
        if self.secret or not then:
            return
        fault = int((r["fault_h"] / self.scene.end) * 1000) + 1
        if then == "break":
            self.time_slider.setValue(fault)
            self.scene.later(2.0, self.play_if_ready)
        elif then == "file":
            self.time_slider.setValue(0)
            self.scene.later(3.3, self.play_if_ready)
        else:
            self.time_slider.setValue(
                max(0, int((r["split_h"] - 0.2) / self.scene.end * 1000)) if self.scene.at == "trip" else 0
            )
            self.play()

    def tell(self):
        long = self.scene.at == "ship" and bool(self.scene.ship_part or self.tests.isChecked())
        self.detail.setStyleSheet("background: rgba(5, 18, 26, 190); border-radius: 6px; padding: 6px" if long else "")
        self.scene.ship_tests = self.scene.at == "ship" and self.tests.isChecked()
        if self.scene.at == "ship":
            head, detail = tests() if self.tests.isChecked() else story(self.scene.ship_part, self.scene.ship_year)
            self.head.setText(head)
            self.detail.setText(detail)
            return self.scene.setAccessibleDescription(f"{head}. {detail}")
        super().tell()
        r, at = self.result, self.scene.at
        own = self.trips[self.trip.currentIndex()][2]
        self.strip.follow()
        if r["status"] == "short":
            return
        if at == "engine":
            head, detail = (
                self.trip.currentText(),
                f"{clock(self.scene.end)} of {'your own' if own else 'real road'} data. {UI.amount_words(r)} {self.sample_note()} {UI.peer_words(r)}".replace(
                    "  ", " "
                ),
            )
        elif at == "heat":
            head, detail = (
                "How the catalyst wakes up",
                f"Glass shows the first half. Copper shows {'driving after the fault starts' if r['simulated'] else 'the second half'}. Missing copper means less NOx was removed. This is an estimate.",
            )
        elif self.scene.file_at is not None:
            head, detail = (
                "Reading the file",
                "Every row of the recording becomes exhaust gas, and then one ridge of the print.",
            )
        else:
            return
        self.head.setText(head)
        self.detail.setText(detail)
        self.scene.setAccessibleDescription(f"{head}. {detail}")

    # ---------- layout
    def place(self):
        s, wide, top = self.scene.scale, self.scene.wide, self.scene.top
        if self.zoom is None or abs(self.zoom - s) > 0.01:
            self.zoom = s
            self.setStyleSheet(self.style_for(s))

        def put(w, x, y, wd, h):
            return w.setGeometry(round(x * s), round(y * s), round(wd * s), round(h * s))

        right = wide - 24
        self.strip.zoom = s
        card = self.scene.at == "card"
        put(self.name, 36, 18, 110, 34)
        put(self.say, 36, 64, 480 if card else 860, 300 + top)
        self.detail.setMaximumWidth(round((470 if card else 860 if self.scene.at == "ship" else 640) * s))
        put(self.own, right - 320, 60, 310, 60)
        for w, width in (
            (self.help_button, 52),
            (self.save_button, 106),
            (self.open_button, 80),
            (self.details_button, 72),
            *zip(reversed(self.nav.values()), (100, 104, 56, 92, 80, 74)),
        ):
            right -= width
            put(w, right, 16, width, 36)
            right -= 6
        put(self.trip, 160, 16, min(260, right - 176), 36)
        y = 722 + top
        put(self.strip, 28, 632 + top, wide - 56, 84)
        put(self.play_button, 36, y, 128, 40)
        x = 180
        for w, width in zip((*self.fault_buttons, self.hide_button), (78, 126, 128, 118, 120)):
            put(w, x, y, width, 40)
            x += width + 6
        for w, v in ((self.size_text, 0), (self.start_text, 1)):
            put(w, wide - 400 + v * 188, y + 1, 182, 20)
        for w, v in ((self.size_slider, 0), (self.start_slider, 1)):
            put(w, wide - 400 + v * 188, y + 15, 170, 34)
        put(self.inside, wide / 2 - 10, 714 + top, 200, 48)
        put(self.xray, wide / 2 - 190, 718 + top, 160, 40)
        [put(b, wide / 2 - 330 + 70 * k, 718 + top, 66, 40) for k, b in enumerate(self.years.values())]
        put(self.apart, wide / 2 + 170, 718 + top, 140, 40)
        put(self.tests, wide / 2 + 320, 718 + top, 120, 40)
        self.scene.at == "ship" and put(self.xray, wide / 2 - 10, 718 + top, 160, 40)
        put(self.foot, 36, 770 + top, 600, 20)
        put(self.details, 0, 238, wide, 392 + top)
        self.details.raise_()

    @staticmethod
    def style_for(s):
        def px(n):
            return f"{max(11, round(n * s))}px"

        return (
            UI.Window.style_for(s)
            + f"""
            QPushButton#main {{ background: {UI.SUN}; color: #2a1a00; border-radius: {round(19 * s)}px; font-weight: 600; border: 0; }}  QPushButton#main:hover {{ background: #ffd77e; }}
            QPushButton#main:focus {{ border: 2px solid white; border-radius: {round(19 * s)}px; }}  QPushButton#main:disabled {{ background: #5c6c80; color: #16202d; }}
            QPushButton#tab {{ border-bottom: 3px solid rgba(255, 255, 255, 40); }}  QPushButton#tab:hover {{ border-bottom-color: white; }}  QPushButton:checked {{ color: {UI.SUN}; }}  QPushButton#tab:checked {{ border-bottom-color: {UI.SUN}; font-weight: 600; }}
            QLabel#detail {{ font-size: {px(17)}; }}"""
        )
