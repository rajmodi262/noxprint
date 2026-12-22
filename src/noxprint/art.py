"""Drawing for the trip scene: sky, land, engine and dashboard icons. Nothing here holds data."""

import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QLinearGradient,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)

GROUND, MID, HIGH = 560, 448, 800  # road edge, exhaust centre, full height, in drawing units
HOT, SUN, DEEP, GREEN = "#ff4a2b", "#ffc42e", "#16202d", "#1d6b4d"


def rgba(r, g, b, a=1.0):
    return QColor(r, g, b, round(255 * max(0, min(1, a))))


def rnd(n):
    """The same 'random' number for the same n, so the scenery does not flicker."""
    x = math.sin(n * 127.1 + 11.7) * 43758.5453
    return x - math.floor(x)


def mix(a, b, k):
    a, b = QColor(a), QColor(b)
    return QColor(*(round(x + (y - x) * k) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3])))


def key(colours, p):
    """Colour at trip progress p (0 to 1) from a list spread evenly over the trip."""
    p = max(0, min(0.9999, p)) * (len(colours) - 1)
    i = int(p)
    return mix(colours[i], colours[i + 1], p - i)


def lin(x0, y0, x1, y1, *colours):
    g = QLinearGradient(x0, y0, x1, y1)
    for i, c in enumerate(colours):
        g.setColorAt(i / (len(colours) - 1), QColor(c))
    return g


def rad(x, y, r, inside, outside):
    g = QRadialGradient(x, y, r)
    g.setColorAt(0, QColor(inside))
    g.setColorAt(1, QColor(outside))
    return g


def face(size, bold=False):
    f = QFont("Bahnschrift")
    f.setPixelSize(size)
    f.setWeight(QFont.DemiBold if bold else QFont.Normal)
    return f


def text(p, s, x, y, size, colour="white", align="left", bold=False):
    f = face(size, bold)
    p.setFont(f)
    p.setPen(QColor(colour))
    w = QFontMetricsF(f).horizontalAdvance(s)
    p.drawText(QPointF(x - {"left": 0, "center": w / 2, "right": w}[align], y), s)


def fill(p, brush):
    p.setPen(Qt.NoPen)
    p.setBrush(
        brush if isinstance(brush, QBrush) else QBrush(brush) if not isinstance(brush, str) else QBrush(QColor(brush))
    )


def stroke(p, colour, width, style=Qt.SolidLine, cap=Qt.FlatCap):
    pen = QPen(QColor(colour), width, style, cap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    return pen


def box(p, x, y, w, h, r, brush):
    fill(p, brush)
    p.drawRoundedRect(QRectF(x, y, w, h), r, r)


def disc(p, x, y, r, brush):
    fill(p, brush)
    p.drawEllipse(QPointF(x, y), r, r)


def poly(p, points, brush):
    fill(p, brush)
    p.drawPolygon(QPolygonF([QPointF(*q) for q in points]))


def line(p, *points):
    p.drawPolyline(QPolygonF([QPointF(*q) for q in points]))


def sky(p, day, roll, wide, rise):
    """`day` is trip progress: the trip runs from dawn to dusk. It says nothing about the real time of day."""
    p.fillRect(
        QRectF(0, -rise, wide, GROUND + rise),
        QBrush(
            lin(
                0,
                -rise,
                0,
                GROUND,
                key(["#2b3f74", "#21608f", "#235f91", "#3c4a86", "#171f45"], day),
                key(["#7d7299", "#4f8db2", "#5893b0", "#a2678a", "#5b4478"], day),
                key(["#ffc08f", "#d3e8ea", "#ddeae2", "#ffab66", "#e8785a"], day),
            )
        ),
    )
    if day > 0.8:
        for i in range(70):
            disc(
                p,
                rnd(i) * wide,
                rnd(i + 50) * (260 + rise) - rise,
                rnd(i + 90) * 1.3 + 0.4,
                rgba(255, 255, 255, (day - 0.8) * 4 * rnd(i + 300)),
            )
    x, y = wide - 600 + day * 400, 500 - math.sin(day * math.pi) * 300 + max(0, day - 0.5) * 120
    disc(p, x, y, 260, rad(x, y, 260, rgba(255, 225, 170, 0.5), rgba(255, 215, 160, 0)))
    disc(p, x, y, 30, key(["#ffd9a0", "#fff6d8", "#fff3cf", "#ffd08a", "#ffb070"], day))
    c = key(["#e9b9b4", "#ffffff", "#ffffff", "#f3b5a0", "#8a6288"], day)
    c.setAlphaF(0.34)
    span = wide + 320
    for i in range(int(span // 312)):
        cx, cy, cloud = (i * 330 + 60 - roll * 16) % span - 160, 210 + rnd(i + 7) * 90, QPainterPath()
        cloud.setFillRule(Qt.WindingFill)
        for k in range(5):
            cloud.addEllipse(QPointF(cx + k * 34, cy - math.sin(k / 4 * math.pi) * 13), 40, 11 + rnd(i * 9 + k) * 6)
        fill(p, c)
        p.drawPath(cloud)


def ridge(p, base, high, speed, seed, colour, roll, wide):
    points = [(0, GROUND)]
    for x in range(0, int(wide) + 12, 10):
        u = (x + roll * speed) / 100 + seed
        points.append(
            (x, base - high * (0.5 + 0.3 * math.sin(u * 0.9) + 0.2 * math.sin(u * 2.3 + 1) + 0.07 * math.sin(u * 6.1)))
        )
    poly(p, points + [(points[-1][0], GROUND)], colour)


def land(p, day, roll, wide):
    ridge(p, 470, 120, 9, 3, key(["#8b7597", "#86aebf", "#8db3bd", "#a77388", "#57456f"], day), roll, wide)
    ridge(p, 510, 95, 26, 9, key(["#5d5a7c", "#5f8f98", "#648f90", "#7a5a78", "#3e3560"], day), roll, wide)
    c = key(["#d9c5d0", "#f4fafb", "#f4fafb", "#e5c0bd", "#8d7ba0"], day)
    c.setAlphaF(0.5)
    for i in range(int(wide // 310)):  # wind turbines
        x, y = (i * 410 + 200 - roll * 40) % (wide + 400) - 100, 430 - rnd(i) * 26
        stroke(p, c, 2.6)
        line(p, (x, y), (x, GROUND - 30))
        for k in range(3):
            a = roll * 5 + i + k * 2.094
            line(p, (x, y), (x + 36 * math.cos(a), y + 36 * math.sin(a)))
    ridge(p, 548, 62, 70, 17, key(["#39465f", "#3c6a64", "#436a58", "#4a4260", "#252547"], day), roll, wide)
    tree = key(["#27344c", "#26514c", "#2d5243", "#332f4d", "#181a38"], day)
    span = wide + 920
    for i in range(int(span // 47)):
        x = (i * 47 + rnd(i) * 30 - roll * 150) % span - 60
        if x < wide + 50:
            h = 18 + rnd(i + 5) * 26
            poly(p, [(x - h * 0.26, GROUND), (x, GROUND - h), (x + h * 0.26, GROUND)], tree)
    p.fillRect(
        QRectF(0, GROUND, wide, 110),
        QBrush(
            lin(
                0,
                GROUND,
                0,
                640,
                key(["#454b5c", "#5a636c", "#5d656b", "#4a4658", "#2a2a43"], day),
                key(["#343a4a", "#474f58", "#4a5257", "#383549", "#1d1d33"], day),
            )
        ),
    )
    p.fillRect(QRectF(0, GROUND + 5, wide, 2), rgba(255, 255, 255, 0.55))
    x = -(roll * 900 % 90)
    while x < wide:
        p.fillRect(QRectF(x, GROUND + 64, 44, 4), rgba(255, 235, 190, 0.8))
        x += 90


def engine_body(p, kind):
    """Engine, catalyst and sensor. x = 0 is the tailpipe. `kind` is the fault pattern found, if any. The engine picture comes from film/engine_film.py."""

    def glow(x, y, r):
        return disc(p, x, y, r, rad(x, y, r, rgba(255, 74, 43, 0.75), rgba(255, 74, 43, 0)))

    fill(p, rgba(8, 10, 24, 0.4))
    p.drawEllipse(QPointF(300, GROUND + 6), 190, 9)
    box(p, 204, 556, 272, 12, 3, "#232c38")
    for x in (116, 196):
        box(p, x, 496, 12, 66, 2, "#2c3644")
    box(p, 100, 556, 124, 8, 3, "#232c38")
    p.drawImage(QRectF(222, 387.5, 247.5, 170), QImage(str(Path(__file__).with_name("engine.png"))))
    for x, w, a, b in (
        (222, 66, "#b86b35", "#ff8a3c"),
        (-4, 104, "#4f86c4", "#6f5a9c"),
    ):  # steel tints: hot near the engine, cooler at the tailpipe
        p.fillRect(QRectF(x, MID - 13, w, 26), QBrush(lin(x, 0, x + w, 0, a, b)))
        p.fillRect(
            QRectF(x, MID - 13, w, 26),
            QBrush(
                lin(0, MID - 13, 0, MID + 13, rgba(255, 255, 255, 0.55), rgba(255, 255, 255, 0), rgba(0, 0, 0, 0.4))
            ),
        )
    fill(p, "#20303f")
    p.drawEllipse(QPointF(-4, MID), 5, 13)
    bad = kind == "less NOx removed"
    if bad:
        glow(161, MID, 105)
    box(
        p,
        98,
        398,
        126,
        100,
        16,
        lin(0, 396, 0, 500, "#ff8a55", "#e3311c", "#7c1018")
        if bad
        else lin(0, 396, 0, 500, "#e0a06b", "#a8623a", "#5f3223"),
    )
    box(p, 110, 410, 102, 76, 7, "#1d1210")
    p.save()
    window = QPainterPath()
    window.addRoundedRect(QRectF(110, 410, 102, 76), 7, 7)
    p.setClipPath(window, Qt.IntersectClip)
    for y in range(8):
        for x in range(10):
            cx, cy = 110 + x * 12 + y % 2 * 6, 412 + y * 10.5
            if bad:
                c = QColor("#3a1512" if rnd(x * 7 + y) > 0.45 else "#ff7a45")
            else:
                c = mix("#7ac6d8", "#f0b565", x / 9)
                c.setAlphaF(0.55 + 0.45 * rnd(x * 3 + y * 5))
            poly(
                p, [(cx + 5.4 * math.cos(k * 1.047 + 0.52), cy + 5.4 * math.sin(k * 1.047 + 0.52)) for k in range(6)], c
            )
    p.restore()
    sensor = bool(kind) and kind.startswith("sensor")
    if sensor:
        glow(50, 424, 62)
    box(p, 40, 404, 20, 40, 5, HOT if sensor else "#f1f5f7")
    box(p, 36, 414, 28, 9, 3, "#8d1712" if sensor else "#7a8794")
    wire = QPainterPath(QPointF(50, 404))
    wire.cubicTo(50, 366, 78, 384, 98, 384)
    stroke(p, "#ff9a80" if sensor else "#1a222d", 3)
    p.drawPath(wire)
    for name, x, y, on in (("Sensor", 42, 336, sensor), ("Catalyst", 164, 360, bad)):
        w = QFontMetricsF(face(16, True)).horizontalAdvance(name) + 20
        box(p, x - w / 2, y, w, 27, 5, HOT if on else rgba(12, 20, 40, 0.82))
        text(p, name, x, y + 19, 16, "white", "center", True)


def engine_moving(p, roll):
    """The cylinders fire in turn while the trip plays."""
    for i, order in enumerate((0, 4, 2, 5, 1, 3)):
        disc(
            p,
            264.5 + i * 31.8,
            433,
            5,
            rgba(255, 170, 60, 0.15 + 0.85 * max(0, math.sin(roll * 60 - order * 1.047)) ** 6),
        )


def icon(p, i, colour):
    """Pictures for the dashboard buttons, centred on 0, 0: engine, catalyst, drifting line, stuck line, question mark."""
    stroke(p, colour, 3, cap=Qt.RoundCap)
    if i == 0:
        for a, b in ((-44, -18), (-8, 8), (18, 44)):
            line(p, (a, 12), (b, 12))
        p.drawRoundedRect(QRectF(-26, -12, 46, 16), 3, 3)
        line(p, (20, -8), (29, -8), (29, 1), (20, 1))
        for x in (-17, -3, 11):
            line(p, (x - 4, -12), (x - 4, -20), (x + 4, -20), (x + 4, -12))
    elif i == 1:
        p.drawRoundedRect(QRectF(-32, -22, 64, 42), 9, 9)
        line(p, (-46, -1), (-32, -1))
        line(p, (32, -1), (46, -1))
        for q in range(3):
            for w in range(5):
                if (q * 5 + w) % 4 != 2:
                    disc(p, -21 + w * 10.5, -11 + q * 10.5, 3, colour)
    elif i == 2:
        line(p, *((-42 + q * 2.1, math.sin(q * 0.75) * 5 - q * q * 0.021 + 14) for q in range(41)))
        p.setOpacity(0.5)
        stroke(p, colour, 3, Qt.DotLine)
        line(p, (-42, 15), (42, 15))
        p.setOpacity(1)
    elif i == 3:
        line(p, *((-42 + q * 2.1, math.sin(q * 0.85) * 12 - 2) for q in range(19)), (-4.2, -6), (42, -6))
        disc(p, 42, -6, 4, colour)
    else:
        text(p, "?", 0, 20, 62, colour, "center", True)
