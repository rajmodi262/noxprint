"""Interactive inspection atlas and elapsed-time instrumentation for NOxPrint Studio."""

from functools import lru_cache
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QPointF, QRectF
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QIcon
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget, QSizePolicy

ATLAS = Path(__file__).with_name("atlas")
VIEWS = {
    "engine": "Inline six",
    "assembly": "Exploded view",
    "cutaway": "Cutaway",
    "crank": "Cranktrain",
    "flow": "Exhaust flow",
    "comb": "SCR catalyst",
    "chamber": "Honeycomb",
    "sensor": "NOx sensor",
}
ICONS = [
    "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    "M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10",
    "M2 12h5l3-9 4 18 3-9h5",
    "M3 19l6-7 4 3 8-10M14 5h7v7",
    "M3 5q9-6 18 0v14q-9 6-18 0zM3 5q9 6 18 0M3 12q9 6 18 0",
    "M4 11a8 8 0 0 1 14-4l2 3M20 4v6h-6M20 13a8 8 0 0 1-14 4l-2-3M4 20v-6h6",
    "M8 4H4v17h16V4h-4M8 2h8v5H8zM8 14l3 3 5-6",
    "M5 2h9l5 5v15H5zM14 2v6h5M9 13h6M9 17h4",
    "M12 2l9 4v6q0 6-9 10-9-4-9-10V6zM8 12l3 3 5-6",
    "M4 5h16v14H4zM10 9l5 3-5 3z",
]


def icon(index):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{ICONS[index]}" stroke="#83ddda" fill="none" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.7"/></svg>'
    pm = QPixmap(44, 44)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    return QIcon(pm)


@lru_cache(maxsize=14)
def frame(name):
    return QPixmap(str(ATLAS / name))


def font(size, bold=False):
    f = QFont("Segoe UI")
    f.setPixelSize(size)
    f.setWeight(QFont.DemiBold if bold else QFont.Normal)
    return f


class Atlas(QWidget):
    picked = Signal(str)

    def __init__(self, view="engine", big=False):
        super().__init__()
        self.view = view
        self.big = big
        self.file = view + ".png"
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(366 if big else 266)
        self.setCursor(Qt.PointingHandCursor)
        self.origin = None
        self.spin = 0
        self.targets = []
        self.setAccessibleName("Illustrative engine. Drag to rotate or select a component.")
        self.setToolTip("Drag the assembled engine to rotate. Select a labeled component to inspect it.")

    def display(self, name):
        self.view = name
        self.file = name + ".png"
        self.spin = 0
        self.update()

    def explode(self, i):
        self.spin = 0
        self.view = "assembly" if i else "engine"
        self.file = f"lift{i:02}.jpg" if i else "engine.png"
        self.update()

    def mousePressEvent(self, event):
        self.origin = event.position()
        self.initial = self.spin

    def mouseMoveEvent(self, event):
        if self.origin is not None and self.view == "engine":
            dx = event.position().x() - self.origin.x()
            self.spin = (self.initial + int(dx / 9)) % 36
            self.file = f"spin{self.spin:02}.jpg" if self.spin else "engine.png"
            self.update()

    def mouseReleaseEvent(self, event):
        if self.origin is None:
            return
        travel = (event.position() - self.origin).manhattanLength()
        self.origin = None
        if travel < 5:
            for rect, name in self.targets:
                if rect.contains(event.position()):
                    self.picked.emit(name)
                    return
            self.picked.emit("engine" if self.big else self.view)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 12, 12)
        p.setClipPath(clip)
        p.fillRect(self.rect(), QColor("#030e19"))
        photo = frame(self.file)
        if photo.isNull():
            photo = frame(self.view + ".png")
        pw = h * 1.6
        left = (w - pw) / 2
        p.drawPixmap(QRectF(left, 0, pw, h), photo, QRectF(photo.rect()))
        for start, end in (
            (max(left, 0), max(left, 0) + pw * 0.20),
            (min(w, left + pw), min(w, left + pw) - pw * 0.20),
        ):
            shade = QLinearGradient(start, 0, end, 0)
            shade.setColorAt(0, QColor("#030e19"))
            shade.setColorAt(1, QColor(3, 14, 25, 0))
            p.fillRect(QRectF(min(start, end), 0, abs(start - end) + 1, h), shade)
        p.setPen(QColor("#f4faff"))
        p.setFont(font(15, True))
        p.drawText(16, 25, VIEWS[self.view])
        p.setFont(font(11, True))
        p.setPen(QColor("#8fb0c3"))
        p.drawText(15, h - 13, "ILLUSTRATION")
        if self.view == "engine":
            p.drawText(w - 117, h - 13, "DRAG TO ROTATE")
        self.targets = []
        if self.view == "engine" and self.file == "engine.png" and w > 340:
            for rx, ry, name, side, yy in (
                (0.50, 0.23, "comb", 0, 0.29),
                (0.632, 0.21, "sensor", 1, 0.29),
                (0.49, 0.62, "cutaway", 0, 0.72),
            ):
                x, y = left + pw * rx, h * ry
                rw = 92
                rect = QRectF(w - rw - 12 if side else 12, h * yy - 13, rw, 26)
                p.setPen(QPen(QColor("#79e9d8"), 1))
                p.drawLine(QPointF(x, y), rect.center())
                p.setBrush(QColor("#49e3c2"))
                p.drawEllipse(QPointF(x, y), 3.5, 3.5)
                p.setBrush(QColor("#123444"))
                p.setPen(QPen(QColor("#2c676c"), 1))
                p.drawRoundedRect(rect, 6, 6)
                p.setFont(font(12, True))
                p.setPen(QColor("#bcf8ed"))
                p.drawText(rect, Qt.AlignCenter, VIEWS[name])
                self.targets.append((rect, name))
        p.end()


class Trace(QWidget):
    """Elapsed-hour axis, explicit gaps and a shared cursor. Optional alert threshold."""

    point = Signal(float)

    def __init__(self, series, dark, limit=None, high=132, gap=0.017, unit=""):
        super().__init__()
        self.series = series
        self.dark = dark
        self.limit = limit
        self.unit = unit
        self.gap = gap
        self.cursor = None
        self.setMinimumWidth(180)
        self.setFixedHeight(high)
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.x0 = series[0][0] if series else 0
        self.x1 = max(series[-1][0], self.x0 + 0.0167) if series else 1
        values = [v[1] for v in series if v[1] is not None]
        self.lo = min([0, *values])
        self.hi = 1 if limit else max([0.01, *values]) * 1.06

    def set_hour(self, h):
        self.cursor = h
        self.update()

    def mouseMoveEvent(self, e):
        k = max(0, min(1, (e.position().x() - 49) / max(self.width() - 72, 1)))
        self.set_hour(self.x0 + k * (self.x1 - self.x0))
        self.point.emit(self.cursor)

    mousePressEvent = mouseMoveEvent

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(font(11))
        w, h = self.width() - 72, self.height() - 47

        def x(v):
            return 49 + w * (v - self.x0) / (self.x1 - self.x0)

        def y(v):
            return 22 + h * (self.hi - v) / (self.hi - self.lo)

        ink = QColor("#a8bdce" if self.dark else "#587188")
        grid = QColor("#324657" if self.dark else "#dce5eb")
        teal = QColor("#46d8c4" if self.dark else "#03847a")
        orange = QColor("#ffb560" if self.dark else "#d36a19")
        for i in range(3):
            yy = 22 + h * i / 2
            p.setPen(grid)
            p.drawLine(49, int(yy), 49 + w, int(yy))
            p.setPen(ink)
            p.drawText(
                QRectF(0, yy - 8, 43, 16),
                Qt.AlignRight | Qt.AlignVCenter,
                f"{self.hi - i * (self.hi - self.lo) / 2:.3g}",
            )
        ticks = min(5, max(2, int(w / 80)))
        for i in range(ticks + 1):
            t = self.x0 + i / ticks * (self.x1 - self.x0)
            p.drawText(QRectF(x(t) - 25, h + 25, 50, 20), Qt.AlignCenter, f"{t:.2f}h")
        if self.limit:
            p.setPen(QPen(orange, 1, Qt.DashLine))
            p.drawLine(49, int(y(self.limit)), w + 49, int(y(self.limit)))
        prev = None
        for pt in self.series:
            t, v = pt[:2]
            if v is None:
                prev = None
                continue
            pos = QPointF(x(t), y(v))
            warning = len(pt) > 2 and pt[2]
            color = orange if warning else teal
            p.setPen(QPen(color, 1.8))
            if prev and t - prev[0] <= self.gap:
                p.drawLine(prev[1], pos)
            p.setBrush(color)
            r = 2.0 if warning else 0.65
            p.drawEllipse(pos, r, r)
            prev = t, pos
        if self.cursor is not None and self.series and self.x0 <= self.cursor <= self.x1:
            t, v, *_ = min(self.series, key=lambda s: abs(self.cursor - s[0]))
            p.setPen(QPen(ink, 1, Qt.DotLine))
            p.drawLine(int(x(self.cursor)), 20, int(x(self.cursor)), 22 + h)
            p.setFont(font(12, True))
            val = "Gap" if v is None or abs(t - self.cursor) > self.gap / 2 else f"{v:.3f} {self.unit}"
            p.drawText(QRectF(45, 0, w, 18), Qt.AlignRight | Qt.AlignVCenter, f"{self.cursor:.2f} h     {val}")
        p.end()
