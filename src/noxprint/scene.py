"""The trip as a day from dawn to dusk. The exhaust trail is the data: its width is NOx compared with the engine's own usual level."""

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPixmap, QPolygonF
from PySide6.QtWidgets import QPushButton, QToolTip, QWidget

from . import art
from .art import GROUND, HIGH, MID, rgba

WIDE, LEFT, ENGINE = 1240, 92, 478  # smallest drawing width, start of the trail, room for the engine
STEP, ROOM = 24, 106  # half width of the trail at the usual level; most that fits above the road
GAP_H = 0.05  # readings further apart than this have missing driving between them
CATALYST, SENSOR = QRectF(96, 356, 130, 144), QRectF(4, 332, 82, 130)  # measured from the tailpipe


def clock(h):
    hours, minutes = divmod(int(h * 60 + 1e-6), 60)
    return f"{hours} h {minutes:02d} min" if hours else f"{minutes} min"


def half_width(times, biggest):
    """Trail half width for a reading `times` the usual level. Real trips run from 0.1 to 500 times, so the scale is logarithmic.
    It shrinks if the `biggest` reading would cover the road; the labelled lines shrink with it."""
    return min(STEP, ROOM / np.log2(1 + biggest)) * np.log2(1 + np.asarray(times, float))


def times_text(x):
    return f"{x:.0f}" if x >= 10 else f"{x:.1f}"


def pieces(hours, keep):
    """Index ranges of kept readings with no missing driving inside."""
    i = np.flatnonzero(keep)
    return [] if not len(i) else np.split(i, np.flatnonzero((np.diff(i) > 1) | (np.diff(hours[i]) > GAP_H)) + 1)


class Drawn(QPushButton):
    """A dashboard button that draws itself: a fault card (icon 0 to 4) or the play button (icon None)."""

    def __init__(self, words, icon=None):
        super().__init__(words)
        self.icon, self.progress, self.running = icon, 1, False
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = self.height() / 112
        p.scale(s, s)
        w = self.width() / s
        live = self.isEnabled()
        if self.icon is None:
            art.stroke(p, "#33445a", 7)
            p.drawEllipse(QPointF(56, 56), 46, 46)
            art.stroke(p, art.SUN if live else "#5c6c80", 7)
            p.drawArc(QRectF(10, 10, 92, 92), 90 * 16, -round(5760 * self.progress))
            c = "white" if live else "#5c6c80"
            if self.running:
                art.box(p, 42, 39, 10, 34, 1, c)
                art.box(p, 60, 39, 10, 34, 1, c)
            else:
                art.poly(p, [(46, 37), (77, 56), (46, 75)], c)
            if self.hasFocus():
                art.stroke(p, "white", 2)
                p.drawEllipse(QPointF(56, 56), 53, 53)
            return
        on = self.isChecked()
        ink = "#2b1d00" if on else "#dbe6ef" if live else "#6c7c90"
        art.box(p, 1, 1, w - 2, 110, 10, art.SUN if on else "#33475f" if self.underMouse() and live else "#26364a")
        if self.hasFocus():
            art.stroke(p, "#16202d" if on else "white", 2)
            p.drawRoundedRect(QRectF(4, 4, w - 8, 104), 8, 8)
        p.save()
        p.translate(w / 2, 43)
        p.scale(0.9, 0.9)
        art.icon(p, self.icon, ink)
        p.restore()
        art.text(p, self.text(), w / 2, 97, 15, ink, "center", on)


class TripView:
    """What every view of a trip needs: the readings, the moment shown and the alarms up to then."""

    def __init__(self):
        self.r, self.t, self.end, self.fault_h, self.secret, self.flash, self.moving, self.hover = (
            None,
            0,
            0,
            None,
            False,
            0,
            False,
            None,
        )
        self.hours = self.times = np.array([])
        self.hit = np.array([], bool)
        self.big = self.usual = 1

    def show_result(self, r):
        self.r, self.hover = r, None
        if r["status"] == "short":
            self.hours = self.times = np.array([])
            self.hit = np.array([], bool)
            self.end, self.big, self.usual = 0, 1, 1
        else:
            self.hours = np.r_[r["normal_h"], r["now_h"]]
            self.times = np.r_[r["normal_ratio"], r["now_ratio"]] / r["normal_median"]
            self.hit = np.r_[np.zeros(len(r["normal_h"]), bool), np.isin(r["now_h"], r["flag_h"][r["flagged"]])]
            self.end, self.usual, self.big = (
                float(self.hours[-1]),
                float(np.percentile(r["normal_ratio"], 95) / r["normal_median"]),
                float(self.times.max()),
            )
        self.t, self.fault_h = self.end, r["fault_h"] if r.get("simulated") else None
        self.update()

    def set(self, **values):
        for k, v in values.items():
            setattr(self, k, v)
        self.update()

    def flag_visible(self):
        return bool(self.end) and self.fault_h is not None and not self.secret and self.t >= self.fault_h

    def alarm(self):
        return not self.secret and bool(self.end) and bool((self.hit & (self.hours <= self.t + 1e-9)).any())

    def found(self):
        """The pattern to show on the engine. The full trip decides it, so it appears only at the end."""
        return self.r.get("kind", "") if self.r and not self.secret and self.t >= self.end else ""

    def value(self, h, readings=None):
        """NOx at hour `h` as a multiple of the usual level. None where driving is missing."""
        hours, times = readings or (self.hours, self.times)
        if not len(hours):
            return None
        i = int(np.abs(hours - h).argmin())
        return float(times[i]) if abs(hours[i] - h) < GAP_H else None

    def reading(self):
        """The reading under the mouse, or the newest one."""
        return self.value(self.t if self.hover is None else self.hover)


class Scene(QWidget, TripView):
    part = Signal(str)  # "catalyst" or "sensor" was clicked
    fault_moved = Signal(float)  # hours into the recording

    def __init__(self):
        QWidget.__init__(self)
        TripView.__init__(self)
        self.setMouseTracking(True)
        self.setAccessibleName("Engine and its exhaust trail")
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.drag, self.kept = False, {}

    def show_result(self, r):
        self.kept = {}
        super().show_result(r)

    # The scene is drawn 800 units high and at least 1240 wide. Extra window width makes the trail longer, extra height makes more sky.
    @property
    def scale(self):
        return min(self.height() / HIGH, self.width() / WIDE)

    @property
    def wide(self):
        return self.width() / self.scale

    @property
    def top(self):
        return self.height() / self.scale - HIGH

    @property
    def tail(self):
        return self.wide - ENGINE

    def x(self, h):
        return self.tail - (self.t - h) * (self.tail - LEFT) / max(self.end, 0.01)

    def hour(self, x):
        return self.t - (self.tail - x) * self.end / (self.tail - LEFT)

    def at(self, pos):
        return QPointF(pos.x() / self.scale, pos.y() / self.scale - self.top)

    def target(self, pos):
        q = self.at(pos)
        if self.flag_visible() and abs(q.x() - self.x(self.fault_h)) < 42 and GROUND - 34 < q.y() < GROUND + 58:
            return "flag"
        return (
            ""
            if self.secret
            else next(
                (n for n, b in (("catalyst", CATALYST), ("sensor", SENSOR)) if b.translated(self.tail, 0).contains(q)),
                "",
            )
        )

    def mousePressEvent(self, e):
        what = self.target(e.position()) if e.button() == Qt.LeftButton else ""
        if what == "flag":
            self.set(drag=True)
        elif what:
            self.part.emit(what)

    def mouseReleaseEvent(self, e):
        self.set(drag=False)

    def mouseMoveEvent(self, e):
        q = self.at(e.position())
        h = self.hour(q.x())
        if self.drag:
            return self.fault_moved.emit(h)
        what = self.target(e.position())
        self.setCursor(Qt.SizeHorCursor if what == "flag" else Qt.PointingHandCursor if what else Qt.ArrowCursor)
        QToolTip.showText(
            e.globalPosition().toPoint(),
            {
                "catalyst": "Click to weaken the catalyst",
                "sensor": "Click to make the sensor drift. Click again to make it stick.",
                "flag": "Drag to change when the fault starts",
            }.get(what, ""),
            self,
        )
        new = (
            h
            if self.end and not self.moving and not what and MID - ROOM < q.y() < GROUND and 0 <= h <= self.t
            else None
        )
        if new != self.hover:
            self.set(hover=new)

    def leaveEvent(self, e):
        self.set(hover=None)

    def paintEvent(self, _):
        p = QPainter(self)
        self.draw(p)

    def draw(self, p):
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        s = self.scale
        p.scale(s, s)
        p.translate(0, self.top)
        day = self.t / self.end if self.end else 0.3
        roll = day * 4.8
        wide = self.wide
        art.sky(p, day, roll, wide, self.top)
        art.land(p, day, 0, wide)
        if self.r is not None and self.end:
            self.trail(p)
            self.signs(p)
        if self.hover is not None:
            p.fillRect(QRectF(self.x(self.hover) - 1, MID - ROOM - 6, 2, 2 * ROOM + 12), QColor("white"))
        p.save()
        p.translate(self.tail, math.sin(roll * 60) * 0.5 if self.moving else 0)
        kind = self.found()
        p.drawPixmap(
            QPointF(-60, 200),
            self.keep(("engine", kind), 560, 410, lambda q: (q.translate(60, -200), art.engine_body(q, kind))),
        )
        art.engine_moving(p, roll)
        p.restore()
        if self.flash > 0:
            p.fillRect(QRectF(0, -self.top, wide, GROUND + self.top), rgba(255, 50, 30, self.flash * 0.3))
        self.dash(p)

    def picture(self):
        """The scene without the dashboard and controls, for the report."""
        k = self.devicePixelRatioF()
        m = QPixmap(round(self.width() * k), round(self.height() * k))
        m.setDevicePixelRatio(k)
        p = QPainter(m)
        self.draw(p)
        p.end()
        return m.copy(0, round((160 + self.top) * self.scale * k), m.width(), round(465 * self.scale * k))

    def keep(self, name, w, h, paint):
        """Detailed parts are drawn once and reused, so the replay stays smooth."""
        k = self.scale * self.devicePixelRatioF()
        name = (name, round(k, 4), round(w))
        if name not in self.kept:
            if len(self.kept) > 12:
                self.kept.clear()
            m = QPixmap(math.ceil(w * k), math.ceil(h * k))
            m.setDevicePixelRatio(k)
            m.fill(Qt.transparent)
            q = QPainter(m)
            q.setRenderHints(QPainter.Antialiasing)
            paint(q)
            q.end()
            self.kept[name] = m
        return self.kept[name]

    def trail(self, p):
        tail, mode = self.tail, "secret" if self.secret else self.found() or "moving"
        for v in (4, 16, 64, 256):  # width scale
            if v > max(self.big * 1.15, 4):
                break
            w = float(half_width(v, self.big))
            art.stroke(p, rgba(255, 255, 255, 0.36), 1)
            art.line(p, (LEFT - 20, MID - w), (tail, MID - w))
            art.text(p, f"{v}×", LEFT - 28, MID - w + 5, 14, "white", "right")
        x0 = max(0, self.x(0))
        art.stroke(p, rgba(255, 255, 255, 0.5), 2, Qt.DotLine)
        art.line(p, (x0, MID), (tail, MID))  # driving that could not be used
        full = self.keep(
            ("trail", mode), tail + 40, 300, lambda q: self.smoke(q, mode)
        )  # the whole trip; the part after now is still hidden behind the tailpipe
        p.save()
        p.setClipRect(QRectF(0, MID - 150, tail, 300), Qt.IntersectClip)
        p.drawPixmap(QPointF((self.end - self.t) * (tail - LEFT) / self.end, MID - 150), full)
        p.restore()
        w = float(half_width(self.usual, self.big))
        pen = art.stroke(p, "white", 2)
        pen.setDashPattern([4.5, 3.5])
        p.setPen(pen)
        for y in (MID - w, MID + w):
            art.line(p, (x0, y), (tail, y))

    def smoke(self, p, mode):
        p.translate(0, 150 - MID)
        hit = self.hit & (mode != "secret")
        tail = self.tail

        def place(h):
            return tail - (self.end - h) * (tail - LEFT) / self.end

        for hot, keep in ((False, ~hit), (True, hit)):
            for i in pieces(self.hours, keep):
                x, w = place(self.hours[i]), half_width(self.times[i], self.big)
                if len(i) == 1:
                    x, w = np.r_[x, x + 1.5], np.r_[w, w]
                path, top = QPainterPath(), MID - float(w.max())
                bottom = 2 * MID - top
                area = QRectF(x[0] - 2, top, x[-1] - x[0] + 4, bottom - top)
                path.addPolygon(
                    QPolygonF(
                        [QPointF(a, MID - b) for a, b in zip(x, w)]
                        + [QPointF(a, MID + b) for a, b in zip(x[::-1], w[::-1])]
                    )
                )
                path.closeSubpath()
                if hot:
                    for wide in (40, 28, 17, 8):
                        art.stroke(p, rgba(255, 70, 40, 0.09), wide)
                        p.drawPath(path)
                p.save()
                p.setClipPath(path, Qt.IntersectClip)
                if hot and mode.startswith("sensor"):  # striped: the reading may be wrong, so this NOx may not be real
                    p.fillRect(area, rgba(84, 20, 44, 0.85))
                    art.stroke(p, "#ff7a5c", 4)
                    for k in np.arange((area.left() - area.height()) // 13 * 13, area.right(), 13):
                        art.line(p, (k, bottom), (k + area.height(), top))
                else:
                    p.setOpacity(0.94)
                    p.fillRect(
                        area,
                        QBrush(
                            art.lin(
                                0,
                                top,
                                0,
                                bottom,
                                *(
                                    ("#8f1420", "#ff5a2c", "#ffd08a", "#ff5a2c", "#8f1420")
                                    if hot
                                    else ("#8d94a8", "#cfd7e0", "#eef2f5", "#c3cad6", "#7d849b")
                                ),
                            )
                        ),
                    )
                    p.setOpacity(1)
                    every = max(
                        1, round(len(self.hours) / (tail - LEFT) * 8)
                    )  # decoration only; the outline carries the data
                    for j in range(0, len(i), every):
                        n = round(self.hours[i[j]] * 600)
                        half = float(w[j])
                        r = 14 + art.rnd(n + 3) * (10 + half * 0.45)
                        cx, cy = float(x[j]), MID + (art.rnd(n) - 0.5) * 1.7 * half
                        light, dark = (
                            (rgba(255, 232, 150, 0.5), rgba(110, 0, 24, 0.42))
                            if hot
                            else (rgba(255, 255, 255, 0.75), rgba(88, 98, 124, 0.42))
                        )
                        c = light if art.rnd(n + 9) > 0.5 else dark
                        art.disc(p, cx, cy, r, art.rad(cx, cy, r, c, rgba(*c.getRgb()[:3], 0)))
                p.restore()
                if hot:
                    art.stroke(p, "#ff9a78", 1.6)
                    p.drawPath(path)

    def signs(self, p):
        flag, each = self.flag_visible(), (self.tail - LEFT) / self.end
        step = next(s for s in (0.5, 1, 2, 5, 10, 1e9) if s * each >= 64)
        for h in np.arange(0, self.t + 1e-9, step):
            x = self.x(h)
            if flag and abs(x - self.x(self.fault_h)) < 62:
                continue
            s = f"{h:g} h"
            w = 34 if len(s) < 5 else 44
            p.fillRect(QRectF(x - 1.5, GROUND + 6, 3, 26), QColor("#d8e0e4"))
            self.board(p, x - w / 2, GROUND + 20, w, 22, s, 14)
        split = self.r["split_h"]
        if self.t >= split:
            x = self.x(split)
            p.fillRect(QRectF(x - 2.5, 300, 5, GROUND - 300), QColor("#c5ced6"))
            self.board(p, x - 170, 284, 164, 30, "Learning its range", 15)
            self.board(p, x + 6, 284, 86, 30, "Checking", 15)
            for y in (294, 304):
                p.fillRect(QRectF(x - 8, y, 16, 4), QColor("#c5ced6"))
        if flag:
            x, y = self.x(self.fault_h), GROUND + 4
            p.fillRect(QRectF(x - 2, y, 4, 50), QColor("#8b98a5"))
            p.save()
            p.translate(x, y)
            big = 1.12 if self.drag else 1
            p.scale(big, big)
            p.rotate(45)
            art.box(p, -25, -25, 50, 50, 5, "#ffa51f")
            art.stroke(p, "#2b1d00", 2.5)
            p.drawRoundedRect(QRectF(-21, -21, 42, 42), 3, 3)
            p.restore()
            art.text(p, "Fault", x, y - 1, 14, "#2b1d00", "center", True)
            art.text(p, "starts", x, y + 12, 13, "#2b1d00", "center", True)
            for k in (-1, 1):
                art.poly(p, [(x + 46 * k, y), (x + 39 * k, y - 6), (x + 39 * k, y + 6)], "white")

    @staticmethod
    def board(p, x, y, w, h, words, size):
        art.box(p, x, y, w, h, 4, art.GREEN)
        art.stroke(p, "white", 1.4)
        p.drawRoundedRect(QRectF(x, y, w, h), 4, 4)
        art.text(p, words, x + w / 2, y + h / 2 + size * 0.36, size, "white", "center", True)

    def dash(self, p):
        wide, alarm = self.wide, self.alarm()
        edge = QPainterPath(QPointF(0, 656))
        edge.quadTo(wide / 2, 626, wide, 656)
        body = QPainterPath(edge)
        body.lineTo(wide, HIGH + 2)
        body.lineTo(0, HIGH + 2)
        art.fill(p, art.lin(0, 640, 0, 800, "#1c2735", "#0f1620"))
        p.drawPath(body)
        art.stroke(p, "#ff5a3a" if alarm else "#4b6077", 2.5)
        p.drawPath(edge)
        v, x, y, r = self.reading() if self.r else None, wide - 150, 744, 84
        top = max(64, 4 ** math.ceil(math.log2(max(getattr(self, "big", 1), 1)) / 2))

        def turn(v):
            return 180 * max(0, min(1, (math.log2(max(v, 1e-6)) + 2) / (math.log2(top) + 2)))

        arc = QRectF(x - r, y - r, 2 * r, 2 * r)

        def ring(a, b, colour):
            art.stroke(p, colour, 14)
            p.drawArc(arc, round((180 - a) * 16), -round((b - a) * 16))

        ring(0, 180, "#2d3e53")
        if self.end:
            ring(0, turn(self.usual), "#6fc3a4")
        if v:
            if v > self.usual:
                ring(turn(self.usual), turn(v), "#ff5a3a" if alarm else art.SUN)
            a = math.radians(180 + turn(v))
            art.stroke(p, "white", 4, cap=Qt.RoundCap)
            art.line(p, (x + 46 * math.cos(a), y + 46 * math.sin(a)), (x + 92 * math.cos(a), y + 92 * math.sin(a)))
        for k, s in ((-r, "¼×"), (r, f"{top}×")):
            art.text(p, s, x + k, y + 20, 13, "#a3b2c2", "center")
        art.text(p, "–" if v is None else times_text(v) + "×", x, y, 42, "white", "center", True)
        art.text(p, "its usual NOx", x, y + 21, 15, "#c8d5e0", "center")
        if self.end:
            art.text(
                p,
                clock(self.t) if self.hover is None else "At " + clock(self.hover),
                x,
                y + 42,
                15,
                "#a3b2c2",
                "center",
            )
