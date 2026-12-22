"""The 3D view: the engine hall, the inside of the exhaust, the trip as mountains, the catalyst as towers and a report card.

Data: the ridges of the print, the crest of the mountains, the towers, the labels and the alarms all come from the result.
Scenery: the gas, the broken honeycomb, the ice and the flying sheet only illustrate it.
The engine is built by film/build_engine.py. The other models and the shaders come from an earlier sketch.
The moving pistons show how an inline six works. Their speed does not come from the recording."""

import math
import sys
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFontMetricsF,
    QImage,
    QLinearGradient,
    QOffscreenSurface,
    QOpenGLContext,
    QPainter,
    QSurfaceFormat,
)
from PySide6.QtOpenGL import (
    QOpenGLBuffer,
    QOpenGLFramebufferObject,
    QOpenGLFramebufferObjectFormat,
    QOpenGLShader,
    QOpenGLShaderProgram,
    QOpenGLTexture,
    QOpenGLVertexArrayObject,
)
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QAbstractButton
from shiboken6 import VoidPtr

from .analyse import PEER_LIMIT
from .scene import GAP_H, HIGH, WIDE, TripView, clock, times_text
from .art import face
from .ship import ShipRoom

HERE = Path(__file__).resolve().parent
SOLID = (("P", 3), ("N", 3), ("M", 2))
LAYOUT = {
    "comb": (("P", 3), ("N", 3), ("Ce", 3), ("M", 3)),
    "gas": (("S", 4),),
    "tiles": (("P", 3), ("S", 4)),
    "floor": (("P", 3), ("Q", 2)),
    "pane": (("P", 3), ("Q", 2)),
    "print": (("P", 3), ("D", 2), ("M", 4), ("Y", 1)),
    "hill": (("P", 3), ("M", 4)),
    "wire": (("P", 4),),
}
SLOT = {n: i for i, n in enumerate(("P", "N", "M", "Ce", "S", "Q", "D", "Y"))}
TRIANGLES, STRIP, POINTS, DEPTH_TEST, BLEND, ONE, SRC_ALPHA, INV_ALPHA, FLOAT, HDR, TEX = (
    4,
    5,
    0,
    0x0B71,
    0x0BE2,
    1,
    0x0302,
    0x0303,
    0x1406,
    0x8C3A,
    0x0DE1,
)
PAINTS = ((0.62, 0.05, 0.05), (0.85, 0.40, 0.04), (0.03, 0.16, 0.46), (0.05, 0.30, 0.22), (0.50, 0.52, 0.54))
CYLINDERS = [
    (-1.58 + i * 0.632, math.radians(throw), math.radians(fire))
    for i, (throw, fire) in enumerate(zip((0, 240, 120, 120, 240, 0), (0, 480, 240, 600, 120, 360)))
]  # place, crank angle, firing angle (order 1-5-3-6-2-4)
CRANK_Y, THROW, ROD, HALL = (
    1.06,
    0.20,
    0.60,
    0.88,
)  # the same sizes as in film/build_engine.py; HALL is the engine's scale
ICE, HOT, AMBER, WHITE, NONE = (0.35, 1.1, 1.35), (1.9, 0.35, 0.08), (1.9, 1.0, 0.2), (1, 1, 1), (0, 0, 0)
SENSOR_X, PRINT_AT, FLOOR = (
    2.85,
    np.array([6.45, -0.02, -0.1]),
    {"engine": 0, "lab": -2.95, "trip": -0.02, "ship": 0, "heat": -0.02, "card": -2.9},
)
LAB_VIEW = ((2.9, 1.5, 15.7), (2.45, 0.02, 0))
CLOSE = {
    "catalyst": ((2.1, 1.9, 7.4), (-1.0, 0.5, 0)),
    "sensor": ((4.0, 1.9, 6.6), (1.6, 0.75, 0)),
    "file": ((-1.6, 2.5, 11.8), (-0.6, 1.6, 0)),
}


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def mix(a, b, k):
    return a + (b - a) * k


def rise(times):
    return 0.42 * np.log2(1 + times)  # height of the mountains: the same log scale as the print


def ease(x):
    x = clamp(x)
    return x * x * x * (x * (6 * x - 15) + 10)


def unit(v):
    return v / (np.linalg.norm(v) or 1)


def place(p=(0, 0, 0), s=1, ry=0, rz=0, rx=0):
    """Matrix: scale, turn about x, z and y, then move."""
    c, q = math.cos, math.sin
    y = np.array([[c(ry), 0, q(ry)], [0, 1, 0], [-q(ry), 0, c(ry)]])
    z = np.array([[c(rz), -q(rz), 0], [q(rz), c(rz), 0], [0, 0, 1]])
    x = np.array([[1, 0, 0], [0, c(rx), -q(rx)], [0, q(rx), c(rx)]])
    m = np.eye(4)
    m[:3, :3] = y @ z @ x * np.broadcast_to(s, 3)
    m[:3, 3] = p
    return m


def look(eye, at):
    z = unit(np.subtract(eye, at))
    x = unit(np.cross((0, 1, 0), z))
    m = np.eye(4)
    m[:3, :3] = x, np.cross(z, x), z
    m[:3, 3] = -m[:3, :3] @ np.asarray(eye)
    return m


def lens(angle, aspect, near=0.04, far=90):
    q, m = 1 / math.tan(angle / 2), np.zeros((4, 4))
    m[0, 0], m[1, 1], m[2, 2], m[2, 3], m[3, 2] = (
        q / aspect,
        q,
        (far + near) / (near - far),
        2 * far * near / (near - far),
        -1,
    )
    return m


ID = place()


def samples(hours, times, hit, at):
    """Readings at the moments `at`: (times the usual level, in alarm, False where driving is missing)."""
    j = np.clip(np.searchsorted(hours, at, "right") - 1, 0, len(hours) - 2)
    a, b = hours[j], hours[j + 1]
    ok = (at >= a) & (at <= b) & (b - a < GAP_H)
    k = np.where(ok, (at - a) / np.maximum(b - a, 1e-9), 0)
    return np.where(ok, times[j] + (times[j + 1] - times[j]) * k, 0), ok & np.where(k < 0.5, hit[j], hit[j + 1]), ok


def spiral(h, first, end, turns=12.5, radius=2.3):
    """Where hour `h` lies on the print. Every hour gets the same length of ridge. The bends only make it look like a finger."""
    k = np.sqrt(np.maximum(0, np.asarray(h, float) - first) / max(end - first, 0.01))
    a = k * turns * 2 * np.pi + 0.6
    q = 0.05 + k * radius
    r = q * (
        1
        + k
        * (0.050 * np.sin(2 * a + 0.9 + k * 2.2) + 0.034 * np.sin(3 * a + 2.1 - k * 3) + 0.018 * np.sin(5 * a + k * 4))
    )
    x, y = np.cos(a) * r, np.sin(a) * r
    b = np.exp(-x * x / 1.1)
    return np.stack(
        [
            x * 0.80 + 0.22 * y * np.exp(-r * 0.8),
            y * np.where(y > 0, 1.10, 1.02) + 0.24 * k * b * np.where(y > 0, 1, -0.55),
            np.zeros_like(x),
        ],
        -1,
    )


def ridge_width(times):
    """Half width of a ridge. It grows with NOx, and neighbouring ridges touch at about 30 times the usual level: the print smudges."""
    return np.clip(0.010 + 0.0235 * np.log2(1 + np.asarray(times, float)), 0.014, 0.125)


def print_mesh(hours, times, hit, count=2600):
    first, end = hours[0], hours[-1]
    h = first + np.linspace(0, 1, count + 1) ** 1.6 * (end - first)
    v, bad, ok = samples(hours, times, hit, h)
    p = spiral(h, first, end)
    d = np.gradient(p, axis=0)[:, :2]
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)

    def side(s):
        return np.column_stack(
            [
                p,
                -d[:, 1],
                d[:, 0],
                h,
                np.where(ok, ridge_width(v), 0.008),
                np.full(len(h), s),
                bad,
                np.where(ok, rise(v), 0),
            ]
        )

    return np.stack([side(-1.0), side(1.0)], 1).reshape(-1, 10)


def hill_mesh(hours, times, hit, count=640, across=12):
    end = hours[-1]
    h = np.linspace(0, end, count + 1)
    v, bad, ok = samples(hours, times, hit, h)
    y = np.where(ok, rise(v), 0.02)[:, None]
    u = np.linspace(-1, 1, across + 1)[None]
    c = np.abs(u)
    n = np.sin((np.arange(count + 1)[:, None] * 13 + np.arange(across + 1)) * 127.1 + 11.7) * 43758.5453
    n -= np.floor(n)
    grid = np.stack(
        np.broadcast_arrays(
            (-9 + 18 * h / end)[:, None],
            np.maximum(0, y * (1 - c) ** 1.15 * np.where(c < 0.01, 1, 0.72 + 0.5 * n)),
            u * (0.55 + 0.55 * y) + np.where(c > 0.01, (n - 0.5) * 0.12, 0),
            h[:, None],
            bad[:, None] * 1.0,
            0.0,
            0.0,
        ),
        -1,
    )  # only the crest is data
    a, b, c_, d = grid[:-1, :-1], grid[1:, :-1], grid[1:, 1:], grid[:-1, 1:]
    return np.stack([a, b, c_, a, c_, d], 2).reshape(-1, 7)


def programs():
    """Compile every shader. Raises RuntimeError if this graphics driver cannot."""
    out, parts = {}, (HERE / "shaders.glsl").read_text(encoding="utf-8").split("//// ")[1:]
    source = {p.split("\n", 1)[0].strip(): "#version 330 core\n" + p.split("\n", 1)[1] for p in parts}
    for name in {k.split()[0] for k in source}:
        p = QOpenGLShaderProgram()
        if not (
            p.addShaderFromSourceCode(QOpenGLShader.Vertex, source[name + " vertex"])
            and p.addShaderFromSourceCode(QOpenGLShader.Fragment, source[name + " fragment"])
        ):
            raise RuntimeError(p.log())
        for a, i in SLOT.items():
            p.bindAttributeLocation(a, i)
        if not p.link():
            raise RuntimeError(p.log())
        out[name] = p
    return out


def surface():
    f = QSurfaceFormat()
    f.setVersion(3, 3)
    f.setProfile(QSurfaceFormat.CoreProfile)
    f.setSwapInterval(1)
    return f


def steady():
    """Keep the check, which runs beside the picture, from holding the picture up."""
    sys.setswitchinterval(0.001)


def works():
    """True if this computer can draw the 3D view at a usable speed. Otherwise the flat view is used."""
    c, s = QOpenGLContext(), QOffscreenSurface()
    c.setFormat(surface())
    s.setFormat(surface())
    s.create()
    if not c.create() or c.format().version() < (3, 3) or not c.makeCurrent(s):
        return False
    try:
        name = str(c.functions().glGetString(0x1F01)).lower()  # software drawing would be far too slow
        programs()
        return not any(w in name for w in ("gdi generic", "llvmpipe", "softpipe", "swiftshader", "basic render"))
    except RuntimeError:
        return False
    finally:
        c.doneCurrent()


class Mesh:
    def __init__(self, gl, p, data, layout, mode=TRIANGLES, shared=False):
        self.gl, self.mode, self.order, self.vao, self.buffer = (
            gl,
            mode,
            None,
            QOpenGLVertexArrayObject(),
            QOpenGLBuffer(),
        )
        self.vao.create()
        self.buffer.create()
        self.vao.bind()
        if isinstance(data, tuple):
            data, order = data
            shared = True
            raw = order.tobytes()
            self.order = QOpenGLBuffer(QOpenGLBuffer.IndexBuffer)
            self.order.create()
            self.order.bind()
            self.order.allocate(raw, len(raw))
        elif shared:  # corners used by several triangles are stored and computed once
            data, order = np.unique(data, axis=0, return_inverse=True)
            raw = order.astype(np.uint32).tobytes()
            self.order = QOpenGLBuffer(QOpenGLBuffer.IndexBuffer)
            self.order.create()
            self.order.bind()
            self.order.allocate(raw, len(raw))
        self.load(data)
        self.count = len(order) if shared else self.count
        at, stride = 0, sum(n for _, n in layout) * 4
        self.buffer.bind()
        for name, n in layout:
            p.enableAttributeArray(SLOT[name])
            p.setAttributeBuffer(SLOT[name], FLOAT, at, n, stride)
            at += n * 4
        self.vao.release()

    def load(self, data):
        raw = np.ascontiguousarray(data, np.float32).tobytes()
        self.count = len(data)
        self.buffer.bind()
        self.buffer.allocate(raw, len(raw))
        self.buffer.release()

    def draw(self):
        self.vao.bind()
        self.gl.glDrawElements(self.mode, self.count, 0x1405, VoidPtr(0)) if self.order else self.gl.glDrawArrays(
            self.mode, 0, self.count
        )
        self.vao.release()


class Tag(QAbstractButton):
    """A label that follows a point in the 3D view. With an action it is a button."""

    LOOKS = {
        "": ("#e00a2531", "#7fa0ab", "white"),
        "on": ("#f3f7f8", "#f3f7f8", "#0a2531"),
        "hot": ("#ff4b2e", "#ff4b2e", "white"),
        "amber": ("#ffc24a", "#ffc24a", "#2a1a00"),
    }

    def __init__(self, parent):
        super().__init__(parent)
        self.look, self.act, self.size_ = None, None, 15
        self.clicked.connect(lambda: self.act and self.act())
        self.setFocusPolicy(Qt.NoFocus)

    def show_at(self, text, x, y, look, act, size):
        size = round(size * (2.9 if look == "number" else 1))
        if (text, look, size) != (self.text(), self.look, self.size_):
            self.look, self.size_ = look, size
            self.setText(text)
            m = QFontMetricsF(face(size, look != "small"))
            self.resize(math.ceil(m.horizontalAdvance(text) + size * 1.8), math.ceil(m.height() + size * 0.7))
            self.update()
        self.act = act
        self.setEnabled(bool(act))
        self.setAttribute(Qt.WA_TransparentForMouseEvents, not act)
        self.setCursor(Qt.PointingHandCursor if act else Qt.ArrowCursor)
        self.move(round(x - self.width() / 2), round(y - self.height() / 2))
        self.show()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(face(self.size_, self.look != "small"))
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        back, edge, ink = self.LOOKS.get(self.look, (None, None, "white"))
        if back:
            if self.act and self.underMouse():
                back, ink = "#ffffff", "#0a2531"
            p.setPen(QColor(edge))
            p.setBrush(QColor(back))
            p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        else:
            p.setPen(QColor(6, 22, 31, 200))
            for d in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                p.drawText(r.translated(*d), Qt.AlignCenter, self.text())
        p.setPen(QColor(ink))
        p.drawText(r, Qt.AlignCenter, self.text())

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()


class World(QOpenGLWidget, TripView, ShipRoom):
    part = Signal(str)  # "catalyst" or "sensor" was clicked
    fault_moved = Signal(float)  # used by the flat view; here the timeline moves the fault
    ship_picked = Signal(str)  # a part of the ship engine was clicked
    picked = Signal(int)  # an engine in the hall was chosen
    looked = Signal(bool)  # the engine was opened or closed
    ticked = Signal()  # a new frame: the replay moves with it
    busy = Signal(bool)  # the camera is flying, so the words should step aside

    def __init__(self):
        super().__init__()
        self.setFormat(surface())
        TripView.__init__(self)
        self.setMouseTracking(True)
        self.setCursor(Qt.OpenHandCursor)
        self.setAccessibleName("3D view of the engine, its exhaust and its NOx print")
        self.lively, self.names, self.chosen, self.kind, self.points, self.clean, self.quiet = (
            True,
            [],
            0,
            0,
            0,
            None,
            False,
        )
        self.at, self.arrive, self.dive, self.fly, self.close_up, self.close_end, self.file_at, self.next_place = (
            "engine",
            0,
            None,
            None,
            "",
            0,
            None,
            "",
        )
        self.opened, self.xray, self.turn = False, 0.0, 0.0
        self.dead = self.ice = self.drift = self.crate = self.unrolled = self.white = self.cut = self.car_y = (
            self.car_slope
        ) = 0.0
        self.camera, self.orbit, self.pointer, self.drag_from, self.moved = None, np.zeros(2), np.zeros(2), None, False
        (
            self.now,
            self.last,
            self.events,
            self.gl,
            self.dirty,
            self.tags,
            self.was_busy,
            self.frames,
            self.coarse,
            self.slow,
        ) = 0.0, time.perf_counter(), [], None, False, [], False, [], 0, 0
        self.due, self.pace = 0.0, QTimer(self)
        self.pace.setSingleShot(True)
        self.pace.setTimerType(Qt.PreciseTimer)
        self.pace.timeout.connect(self.tick)
        self.frameSwapped.connect(self.swapped)
        self.ticker = QTimer(self)
        self.ticker.setInterval(250)
        self.ticker.timeout.connect(self.wake)  # the screen sets the pace; the timer only restarts it

    # The controls on top use the same drawing units as the flat view.
    scale = property(lambda self: min(self.height() / HIGH, self.width() / WIDE))
    wide = property(lambda self: self.width() / self.scale)
    top = property(lambda self: self.height() / self.scale - HIGH)

    # ---------- what the window asks for
    def show_result(self, r):
        super().show_result(r)
        self.dirty = bool(self.end)
        if self.end and not r["simulated"]:
            self.clean = self.hours, self.times

    def later(self, seconds, act, travel=False):
        self.events.append((self.now + (seconds if self.lively else 0), act, travel))

    def cancel(self):
        """Forget a planned replay, but never a journey that has begun: the screen would stay dark."""
        self.events = [e for e in self.events if e[2]]

    def age(self, start):
        return self.now - start if self.lively else 1e3

    def go(self, where, then=None):
        """Travel to another place. From the engine, the camera dives into its exhaust."""
        self.events.clear()
        self.close_up = ""
        self.orbit[:] = 0
        self.fly = None
        if where == "lab" and self.at == "engine" and self.lively:
            self.dive = self.now
            self.later(
                1.45,
                lambda: (
                    self.land("lab"),
                    setattr(self, "fly", self.now),
                    setattr(self, "white", 1.6),
                    then and then(),
                ),
                True,
            )
        else:
            self.dive, self.next_place = None, where
            self.later(0.26, lambda: (self.land(where), then and then()), True)

    def land(self, where):
        (
            self.at,
            self.arrive,
            self.next_place,
            self.dive,
            self.fly,
            self.camera,
            self.unrolled,
            self.close_up,
            self.file_at,
        ) = where, self.now, "", None, None, None, 0.0, "", None

    def open_engine(self, on):
        """Turn the outside of the engine to glass, so the pistons can be seen."""
        self.opened = on
        self.looked.emit(on)

    def look_close(self, part, seconds=2.9):
        self.close_up, self.close_end = part, self.now + (seconds if self.lively else 0)

    def open_file(self):
        self.land("lab")
        self.events.clear()
        self.file_at = self.now
        self.look_close("file", 5.2)
        self.later(4.9, lambda: setattr(self, "file_at", None))

    def picture(self):
        """The exhaust and the whole print without any controls, for the report."""
        keep = (
            self.at,
            self.camera,
            self.t,
            self.crate,
            self.fly,
            self.dive,
            self.file_at,
            self.white,
            self.cut,
            self.flash,
            self.orbit,
            self.pointer,
            self.dead,
            self.ice,
            self.drift,
            self.arrive,
        )
        (
            self.at,
            self.camera,
            self.t,
            self.crate,
            self.fly,
            self.dive,
            self.file_at,
            self.white,
            self.cut,
            self.flash,
            self.orbit,
            self.pointer,
        ) = (
            "lab",
            [np.array(v, float) for v in LAB_VIEW],
            self.end,
            0,
            None,
            None,
            None,
            0,
            0,
            0,
            np.zeros(2),
            np.zeros(2),
        )
        self.dead, self.ice, self.drift = (
            (min(0.9, self.points * 0.044) if self.kind == 1 else 0),
            float(self.kind == 3),
            float(self.kind == 2),
        )
        self.makeCurrent()
        f = QOpenGLFramebufferObject(self.pixels())
        self.render(f.handle(), self.pixels())
        image = f.toImage()
        self.doneCurrent()
        (
            self.at,
            self.camera,
            self.t,
            self.crate,
            self.fly,
            self.dive,
            self.file_at,
            self.white,
            self.cut,
            self.flash,
            self.orbit,
            self.pointer,
            self.dead,
            self.ice,
            self.drift,
            self.arrive,
        ) = keep
        return image.copy(0, round(image.height() * 0.10), image.width(), round(image.height() * 0.68))

    # ---------- time
    def showEvent(self, e):
        super().showEvent(e)
        self.last = time.perf_counter()
        self.ticker.start()

    def hideEvent(self, e):
        super().hideEvent(e)
        self.ticker.stop()

    def wake(self):
        if not self.window().isMinimized() and time.perf_counter() - self.last > 0.2:
            self.tick()
            self.update()

    def swapped(self):
        """A frame is on the screen: plan the next one. On a fast screen an even 60 looks smoother than an uneven 120."""
        if self.pace.isActive() or not self.gl:
            return
        # Give the analysis worker time between draws while the requested result is pending.
        if getattr(self.window(), "busy", False):
            self.pace.start(45)
            return
        if self.window().screen().refreshRate() < 90:
            return self.tick()
        now = time.perf_counter()
        self.due = max(self.due + 1 / 60, now)
        self.pace.start(round((self.due - now) * 1000))

    def tick(self):
        if not self.gl:
            return
        n = time.perf_counter()
        gone, self.last = n - self.last, n
        self.step(min(0.05, gone))
        self.ticked.emit()
        self.label()
        self.update()
        if gone < 0.1:
            self.frames.append(gone)  # a longer stop is not the graphics
        if len(self.frames) >= 40:  # a slow computer gets a less sharp picture instead of a slow one
            self.slow = self.slow + 1 if sorted(self.frames)[26] > 0.021 else 0
            self.frames.clear()
            if self.slow > 1 and self.coarse < 3:
                self.slow = 0
                self.coarse += 1
                self.makeCurrent()
                self.make_targets()
                self.doneCurrent()

    def step(self, dt):
        self.now += dt
        ready = [e[1] for e in self.events if e[0] <= self.now]
        self.events = [e for e in self.events if e[0] > self.now]
        for a in ready:
            a()
        fast = dt if self.lively else 1e3

        def near(s):
            return 1 - math.exp(-fast * s)

        def to(a, b, s):
            return b if abs(b - a) <= s * fast else a + math.copysign(s * fast, b - a)

        on = not self.secret and self.kind and (self.fault_h is None or self.t >= self.fault_h)
        self.white = max(0, self.white - fast * 2.2)
        self.cut = to(self.cut, 1.0 if self.next_place else 0.0, 4)
        self.dead = to(self.dead, min(0.9, self.points * 0.044) if on and self.kind == 1 else 0.0, 0.55)
        self.ice = to(self.ice, float(on and self.kind == 3), 1.1)
        self.drift = to(self.drift, float(on and self.kind == 2), 1.1)
        self.crate = to(self.crate, float(self.secret), 0.9)
        self.xray = to(self.xray, float(self.opened), 0.55)
        self.turn += fast * 5 if self.lively else 0
        if self.at == "ship" and self.gl:
            self.ship_step(to)
        if self.at == "trip":
            self.unrolled = min(1, self.unrolled + fast / 2.3)
        if self.end:
            h = self.t + np.arange(-3, 4) * 0.02
            v, _, ok = samples(self.hours, self.times, self.hit, h)
            y = float(rise(v[ok]).mean()) if ok.any() else 0.03
            self.car_y += (y - self.car_y) * near(9 if self.moving else 30)
            slope = math.atan2(float(rise(v[-1]) - rise(v[0])), 18 * 0.12 / self.end) if ok.all() else 0
            self.car_slope += (clamp(slope, -0.5, 0.5) * 0.6 - self.car_slope) * near(6)
        if self.fly is not None:
            q = (self.now - self.fly) / 5.2
            if q >= 1:
                self.fly = None
            else:  # through one channel of the honeycomb, past the sensor, then back
                x = mix(-8.5, 3.2, ease(q / 0.72) * 0.96 + q * 0.04)
                pull = ease((q - 0.52) / 0.48)
                z = 0.3 * ease((x - 1.2) / 1.2)
                self.camera = [
                    mix(np.array([x, 0, z]), np.array(LAB_VIEW[0]), pull),
                    mix(np.array([x + 2, 0, z]), np.array(LAB_VIEW[1]), pull),
                ]
        if self.fly is None:
            want = [np.array(v, float) for v in self.view()]
            k = near(14 if self.dive is not None else 1.6 if self.at == "trip" and not self.moving else 3.2)
            self.camera = want if self.camera is None else [mix(a, b, k) for a, b in zip(self.camera, want)]
        if self.drag_from is None and self.at != "card":
            self.orbit *= 1 - near(0.8)
        is_busy = self.fly is not None or self.dive is not None or self.cut > 0.05
        if is_busy != self.was_busy:
            self.was_busy = is_busy
            self.busy.emit(is_busy)

    def bay_x(self, i):
        return (i - 1.5) * 8.6

    def view(self):
        def wave(s):
            return math.sin(self.now * s) if self.lively else 0

        if self.at == "engine":
            x = self.bay_x(self.chosen)
            far = np.array([[x + 2.6, 3.1, 12.2], [x - 1.75, 2.18, 0]])
            return (
                far
                if self.dive is None
                else mix(
                    far, np.array([[x - 0.9, 3.42, 1.0], [x + 0.1, 3.33, -1.2]]), ease((self.now - self.dive) / 1.5)
                )
            )
        if self.at == "lab":
            return CLOSE[self.close_up] if self.close_up and self.now < self.close_end else LAB_VIEW
        if self.at == "trip":
            x = self.line_x(self.t)
            if self.moving and self.unrolled >= 1:
                return (x - 4.0, self.car_y + 2.2, 4.6), (x + 1.2, self.car_y - 0.35, 0)
            return ((0, 2.6, 19), (0, 2.0, 0)) if self.unrolled < 1 else ((wave(0.12) * 2.5, 6.8, 23.0), (0, 1.9, 0))
        if self.at == "ship":
            return self.ship_view(wave)
        if self.at == "heat":
            return (-4.2 + wave(0.2) * 0.8, 5.6, 13.6), (-0.9, 2.35, 0)
        return (wave(0.5), 0.4, 11.6), (-1.2, -0.12, 0)

    def line_x(self, h):
        return -9 + 18 * h / max(self.end, 0.01)

    # ---------- mouse
    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return super().mousePressEvent(e)
        self.drag_from, self.moved = e.position(), False
        self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        p = e.position()
        self.pointer[:] = p.x() / self.width() * 2 - 1, p.y() / self.height() * 2 - 1
        if self.drag_from is None:
            return
        d = p - self.drag_from
        if not self.moved and d.manhattanLength() < 6:
            return
        self.moved, self.drag_from = True, p
        m = {"card": 9, "engine": 0.7}.get(self.at, 1.2)
        self.orbit[:] = (
            clamp(self.orbit[0] + d.x() * (0.008 if self.at == "card" else -0.005), -m, m),
            clamp(self.orbit[1] + d.y() * 0.004, -0.3, 0.6),
        )

    def mouseReleaseEvent(self, e):
        if self.drag_from is None:
            return super().mouseReleaseEvent(e)
        self.drag_from = None
        self.setCursor(Qt.OpenHandCursor)
        if self.moved or self.was_busy:
            return

        def near(p):
            return math.hypot(*(np.array(self.screen(p)[:2]) - (e.position().x(), e.position().y()))) / self.scale

        if self.at == "engine":
            d, i = min((near((self.bay_x(i), 1.7, 0)), i) for i in range(len(self.names)))
            if d < 150 and i != self.chosen:
                self.picked.emit(i)
            elif d < 150:
                self.open_engine(not self.opened)
        elif self.at == "ship":
            self.ship_picked.emit(self.ship_near(e.position().x(), e.position().y(), 70 * self.scale))
        elif self.at == "lab" and not self.secret:
            if near((0, 0, 0)) < 110:
                self.part.emit("catalyst")
            elif near((SENSOR_X, 0.4, 0)) < 60:
                self.part.emit("sensor")

    # ---------- labels
    def screen(self, p):
        q = self.vp @ np.array([*p, 1.0])
        w = q[3] if abs(q[3]) > 1e-6 else 1e-6
        return (q[0] / w * 0.5 + 0.5) * self.width(), (0.5 - q[1] / w * 0.5) * self.height(), q[3]

    def label(self):
        used = []
        low = self.height() - (90 if self.at in ("engine", "card", "heat", "ship") else 175) * self.scale

        def tag(text, p, look="", act=None, keep=False):
            x, y, w = self.screen(p)
            m = 64 * self.scale
            if keep:
                x = clamp(x, m, self.width() - m)
            if w <= 0 or not m * 0.8 <= x <= self.width() - m * 0.8 or not 60 * self.scale < y < low:
                return
            if len(used) == len(self.tags):
                self.tags.append(Tag(self))
            t = self.tags[len(used)]
            t.show_at(text, x, y, look, act, round(15 * self.scale))
            used.append(t)

        if self.r and not self.was_busy and not self.quiet and self.camera is not None:
            self.aim(self.width() / max(1, self.height()))
            self.put_labels(tag)
        for t in self.tags[len(used) :]:
            t.hide()

    def put_labels(self, tag):
        r, found = self.r, self.found()
        v = self.value(self.t)
        if self.at == "engine":
            for i, n in enumerate(self.names):
                if abs(i - self.chosen) == 1:
                    tag(
                        n + " ›" if i > self.chosen else "‹ " + n,
                        (self.bay_x(i) + 0.1, 0.2, 0),
                        "",
                        lambda i=i: self.picked.emit(i),
                        abs(i - self.chosen) == 1,
                    )
            return
        if self.at == "ship":
            return (
                None if self.ship_tests else self.ship_labels(tag)
            )  # these numbers belong to another engine than the tests
        if not self.end:
            return
        if self.at == "lab" and not (self.close_up and self.now < self.close_end) and self.file_at is None:
            if self.crate < 0.5:
                tag(
                    "Catalyst: click to smash",
                    (0, -1.85, 0),
                    "hot" if found == "less NOx removed" else "",
                    lambda: self.part.emit("catalyst"),
                )
                tag(
                    "Sensor: click to freeze" if self.kind == 2 else "Sensor: click to bend",
                    (SENSOR_X + 0.1, -1.05, 0),
                    "hot" if found.startswith("sensor") else "",
                    lambda: self.part.emit("sensor"),
                )
            x = SENSOR_X + (0.45 if self.crate < 0.5 else -0.75)  # inside the crate, not across its frame
            tag("–" if v is None else times_text(v) + "×", (x, -1.78, 0), "number")
            tag(f"its usual reading, at {clock(self.t)}", (x, -2.2, 0), "small")
        if self.at == "trip" and self.unrolled >= 1:
            split, fault = r["split_h"], self.fault_h if not self.secret else None
            tag(
                "No usable reading" if v is None else times_text(v) + "× usual",
                (self.line_x(self.t), self.car_y + 1.05, 0),
                "on",
                None,
                True,
            )
            if fault is None or self.line_x(fault) - self.line_x(split) > 1:
                tag("Checking starts", (self.line_x(split), 1.8, 0), "small")
            if fault is not None:
                tag("Fault starts", (self.line_x(fault), 2.2, 0), "amber")
            tag("Top of its usual range", (-7.6, float(rise(self.usual)) + 0.12, 1.9), "small")
        if self.at == "heat":
            for i, (c, b, a) in enumerate(zip(r["temperature"], r["before"], r["after"])):
                x = (i - (len(r["temperature"]) - 1) / 2) * 0.98
                if i % 2 == 0:
                    tag(f"{c:.0f}°C", (x, -0.2, 0.5), "small")
                if b - a >= 4:
                    tag(
                        f"{max(0, b):.0f} to {max(0, a):.0f}%", (x, clamp(b / 100) * 3 + 0.3 + i % 2 * 0.34, 0), "amber"
                    )

    # ---------- drawing
    def initializeGL(self):
        self.gl = QOpenGLContext.currentContext().extraFunctions()
        self.programs = programs()
        self.places = {n: {} for n in self.programs}
        self.empty = QOpenGLVertexArrayObject()
        self.empty.create()
        with np.load(HERE / "models3d.npz") as m:
            self.mesh = {
                n: Mesh(
                    self.gl,
                    self.programs["solid"],
                    m[n],
                    LAYOUT.get(n, SOLID),
                    POINTS if n == "gas" else TRIANGLES,
                    n != "gas",
                )
                for n in m.files
            }
        self.load_ship(lambda data: Mesh(self.gl, self.programs["solid"], data, SOLID))
        for n, mode in (("print", STRIP), ("hill", TRIANGLES), ("wire", STRIP)):
            self.mesh[n] = Mesh(
                self.gl, self.programs["solid"], np.zeros((3, sum(k for _, k in LAYOUT[n]))), LAYOUT[n], mode
            )
        q = QImage(512, 512, QImage.Format_RGBA8888)
        q.fill(Qt.transparent)
        p = QPainter(q)
        p.setFont(face(400, True))
        p.setPen(Qt.white)
        p.drawText(q.rect(), Qt.AlignCenter, "?")
        p.end()
        self.ask, self.card_face, self.targets, self.dirty = self.texture(q), None, None, bool(self.end)
        QOpenGLContext.currentContext().aboutToBeDestroyed.connect(self.forget)

    def forget(self):
        self.makeCurrent()
        self.mesh = self.ship = self.programs = self.targets = self.ask = self.card_face = self.gl = None
        self.doneCurrent()

    @staticmethod
    def texture(image):
        t = QOpenGLTexture(image.flipped(Qt.Vertical))
        t.setMinMagFilters(QOpenGLTexture.LinearMipMapLinear, QOpenGLTexture.Linear)
        t.setWrapMode(QOpenGLTexture.ClampToEdge)
        return t

    def pixels(self):
        k = (
            min(self.devicePixelRatioF(), 1.5, math.sqrt(1.2e6 / max(1, self.width() * self.height())))
            * (1, 0.85, 0.75, 0.55)[self.coarse]
        )
        return QSize(max(16, round(self.width() * k)), max(16, round(self.height() * k)))

    def resizeGL(self, w, h):
        self.make_targets()

    def make_targets(self):
        size = self.pixels()
        w, h = size.width(), size.height()

        def target(w, h, samples=0):
            f = QOpenGLFramebufferObjectFormat()
            f.setInternalTextureFormat(HDR)
            f.setSamples(samples)
            if samples:
                f.setAttachment(QOpenGLFramebufferObject.Depth)
            t = QOpenGLFramebufferObject(QSize(max(1, w), max(1, h)), f)
            if not samples:
                self.gl.glBindTexture(TEX, t.texture())
                for k, v in ((0x2801, 0x2601), (0x2800, 0x2601), (0x2802, 0x812F), (0x2803, 0x812F)):
                    self.gl.glTexParameteri(TEX, k, v)
            return t

        flat = target(w, h)
        self.targets = (
            target(w, h, 4),
            flat,
            [target(w // 4, h // 4) for _ in "ab"],
            [target(w // 16, h // 16) for _ in "ab"],
        )

    def paintGL(self):
        if self.camera is None:
            self.step(0)
        k = self.devicePixelRatioF()
        self.render(self.defaultFramebufferObject(), QSize(round(self.width() * k), round(self.height() * k)))

    def use(self, name, vp=None, **values):
        p = self.programs[name]
        p.bind()
        for k, v in {
            "VP": ID if vp is None else vp,
            "Mo": ID,
            "eye": self.eye,
            "T": self.now if self.lively else 5.0,
            **values,
        }.items():
            self.put(name, k, v)

    def put(self, name, k, v):
        known = self.places[name]
        if k not in known:
            known[k] = self.programs[name].uniformLocation(k)
        at, g = known[k], self.gl
        if at < 0:
            return
        if isinstance(v, (int, float)):
            g.glUniform1f(at, float(v))
        elif len(v) == 4:
            g.glUniformMatrix4fv(at, 1, 0, v.T.ravel().tolist())
        elif len(v) == 3:
            g.glUniform3f(at, *map(float, v))
        else:
            g.glUniform2f(at, *map(float, v))

    def glass(self, on):
        g = self.gl
        if on:
            g.glEnable(BLEND)
            g.glBlendFunc(ONE, ONE)
            g.glDepthMask(0)
        else:
            g.glDisable(BLEND)
            g.glDepthMask(1)

    def full(self):
        self.empty.bind()
        self.gl.glDrawArrays(TRIANGLES, 0, 3)
        self.empty.release()

    def refresh(self):
        """Rebuild the parts that come from the result."""
        self.dirty = False
        self.mesh["print"].load(print_mesh(self.hours, self.times, self.hit))
        self.mesh["hill"].load(hill_mesh(self.hours, self.times, self.hit))
        self.card_face = None

    def card_picture(self):
        from .app import FAULTS, words

        r, w, h = self.r, 700, 940
        q = QImage(w, h, QImage.Format_RGBA8888)
        p = QPainter(q)
        p.setRenderHint(QPainter.Antialiasing)
        c = QLinearGradient(0, 0, w, h)
        for at, colour in (
            (0, "#0c3a48"),
            (0.55, "#08222f"),
            (1, "#5a1c10" if r["status"] == "pattern" else "#0b4a50"),
        ):
            c.setColorAt(at, QColor(colour))
        p.fillRect(q.rect(), c)
        p.setPen(Qt.white)
        p.setFont(face(40, True))
        p.drawText(QPointF(44, 72), "NOxPrint")
        name = QFontMetricsF(p.font()).elidedText(self.names[self.chosen] if self.names else "", Qt.ElideRight, 390)
        p.drawText(QRectF(256, 30, 400, 60), Qt.AlignRight | Qt.AlignVCenter, name)
        p.setPen(QColor(255, 255, 255, 64))
        p.drawRect(44, 96, w - 88, 560)
        p.setPen(Qt.white)
        p.setFont(face(44, True))
        box = p.boundingRect(QRectF(44, 668, w - 88, 110), Qt.TextWordWrap, words(r)[0])
        p.drawText(box, Qt.TextWordWrap, words(r)[0])
        p.setPen(QColor("#c9dbe0"))
        p.setFont(face(27))
        p.drawText(
            QPointF(44, box.bottom() + 36),
            f"{clock(self.end)} recorded"
            if r["peer"] is None
            else f"{clock(self.end)}, {r['peer']:.2f} g NOx per kg CO2 (limit {PEER_LIMIT:.2f})",
        )
        if r["simulated"]:
            _, kind, _, step, wording = FAULTS[self.kind]
            p.fillRect(QRectF(44, box.bottom() + 56, w - 88, 44), QColor("#ffc24a"))
            p.setPen(QColor("#2a1a00"))
            p.setFont(face(24, True))
            p.drawText(
                QPointF(58, box.bottom() + 87),
                "Simulated fault: "
                + FAULTS[self.kind][0].lower()
                + (", " + wording.format(self.points) if wording else ""),
            )
        p.end()
        return q

    def aim(self, aspect):
        """Point the camera. The labels use it too, so they never lag a frame behind the picture."""
        self.angle = 0.56 * max(1, 1.62 / aspect)
        eye, at = self.camera
        if self.fly is None and self.dive is None and self.at != "card":
            a, b, v = self.orbit[0] + self.pointer[0] * 0.07, self.orbit[1] + self.pointer[1] * 0.04, eye - at
            s, c = math.sin(a), math.cos(a)
            eye = np.array(
                [
                    at[0] + v[0] * c + v[2] * s,
                    max(FLOOR[self.at] + 0.25, at[1] + v[1] + b * np.linalg.norm(v)),
                    at[2] - v[0] * s + v[2] * c,
                ]
            )
        self.eye = eye
        self.vp = lens(self.angle, aspect) @ look(eye, at)
        return eye, at

    def render(self, out, size):
        g = self.gl
        depth = 0x0100
        if not self.targets:
            self.make_targets()
        if self.dirty:
            self.refresh()
        soft, flat, near, far = self.targets
        w, h = flat.width(), flat.height()
        aspect = w / h
        self.height_px = h
        eye, at = self.aim(aspect)
        down = unit(at - eye)[1]
        floor = FLOOR[self.at]
        soft.bind()
        g.glViewport(0, 0, w, h)
        g.glDepthMask(1)
        g.glClear(depth)
        g.glDisable(DEPTH_TEST)
        g.glDisable(BLEND)
        g.glDisable(0x0B44)
        g.glEnable(0x8642)
        self.use(
            "back",
            asp=aspect,
            red=(0.35 if self.at not in ("engine", "ship") and self.alarm() else 0) + self.flash,
            pan=(self.pointer[0] * 0.02, 0),
            hor=clamp(0.5 - down / math.tan(self.angle / 2) / 2, -1, 2),
        )
        self.full()
        g.glEnable(DEPTH_TEST)
        if (
            self.fly is None and self.dive is None
        ):  # the shiny floor: draw the scene upside down, then a dark floor over it
            self.eye = np.array([eye[0], 2 * floor - eye[1], eye[2]])
            self.scene(self.vp @ place((0, 2 * floor, 0), (1, -1, 1)), True)
            self.eye = eye
            self.use("flat", self.vp, Mo=place((0, floor, 0)), mode=0, a=1, col=WHITE)
            g.glEnable(BLEND)
            g.glBlendFunc(SRC_ALPHA, INV_ALPHA)
            g.glClear(depth)
            self.mesh["floor"].draw()
            g.glDisable(BLEND)
        self.scene(self.vp, False)
        g.glDisable(DEPTH_TEST)
        QOpenGLFramebufferObject.blitFramebuffer(flat, soft)
        g.glActiveTexture(0x84C0)

        def blur(a, b, x, y, cut=0.0):
            b.bind()
            g.glViewport(0, 0, b.width(), b.height())
            g.glBindTexture(TEX, a.texture())
            self.use("blur", d=(x / b.width(), y / b.height()), cut=cut)
            self.full()

        blur(flat, near[0], 1, 0, 0.85)
        blur(near[0], near[1], 0, 1)
        blur(near[1], far[0], 1.2, 0)
        blur(far[0], far[1], 0, 1.2)
        blur(far[1], far[0], 2, 0)
        blur(far[0], far[1], 0, 2)
        g.glBindFramebuffer(0x8D40, out)
        g.glViewport(0, 0, size.width(), size.height())
        self.use("end", white=self.white, dark=clamp(self.cut))
        for i, (name, t) in enumerate((("tx", flat), ("b1", near[1]), ("b2", far[1]))):
            g.glActiveTexture(0x84C0 + i)
            g.glBindTexture(TEX, t.texture())
            g.glUniform1i(self.programs["end"].uniformLocation(name), i)
        self.full()
        g.glActiveTexture(0x84C0)
        self.programs["end"].release()

    def scene(self, vp, mirror):
        getattr(self, "draw_" + self.at)(vp, mirror)

    def draw_one_engine(self, vp, m, paint, lamp=1, ghost=0, turn=0, xray=0.0):
        """The whole engine. `ghost` turns it to glass, `xray` (0 to 1) opens it from one end to the other."""
        look = dict(paint=paint, lamp=lamp, glow=(1.3, 0.35, 0.05))
        sweep = -2.5 + xray * 5.3
        mesh = self.mesh
        self.use("solid", vp, Mo=m, ghost=ghost, side=float(0 < xray < 1), sweep=sweep, **look)
        if ghost:
            self.glass(True)
        if xray < 1:
            mesh["engine"].draw()
        self.put("solid", "side", 0.0)
        mesh["belt"].draw()
        for part, at, speed in (("pulley", (2.07, CRANK_Y, 0), 1), ("fan", (2.24, 1.92, 0), 1.4)):
            self.put("solid", "Mo", m @ place(at, 1, 0, 0, turn * speed))
            mesh[part].draw()
        if ghost:
            self.glass(False)
        if not (xray or ghost):
            return
        self.use(
            "solid",
            vp,
            Mo=m @ place((0, CRANK_Y, 0), 1, 0, 0, turn),
            ghost=0,
            side=float(0 < xray < 1 and not ghost) * -1,
            sweep=sweep,
            paint=paint,
            lamp=1,
            glow=NONE,
        )
        self.put("solid", "side", 0.0)
        mesh["crank"].draw()
        for x, throw, fire in CYLINDERS:
            if not ghost and x > sweep:
                continue
            a = turn + throw
            s = THROW * math.sin(a)
            pin = CRANK_Y + THROW * math.cos(a) + math.sqrt(ROD**2 - s**2)
            flash = math.exp(-((turn - fire) % (4 * math.pi)) * 1.6)
            self.put("solid", "glow", np.array([2.6, 0.95, 0.18]) * flash * 1.6)
            self.put("solid", "Mo", m @ place((x, pin, 0)))
            mesh["piston"].draw()
            self.put("solid", "glow", NONE)
            self.put("solid", "Mo", m @ place((x, pin, 0), 1, 0, 0, -math.asin(s / ROD)))
            mesh["rod"].draw()
        if ghost:
            return
        self.glass(True)
        self.use("solid", vp, Mo=m, ghost=0.55, side=-1.0, sweep=sweep, **look)
        mesh["engine"].draw()
        self.put("solid", "side", 0.0)
        self.use("glass", vp, tint=(0.10, 0.45, 0.55), amt=0.55, left=-99)
        for x, _, _ in CYLINDERS:
            if x < sweep:
                self.put("glass", "Mo", m @ place((x, 0, 0)))
                mesh["liner"].draw()
        self.glass(False)

    def draw_print(self, vp, m, now, bright=1.0, un=0.0):
        self.use(
            "print",
            vp,
            Mo=m,
            now=now,
            un=un,
            end=self.end,
            show=not self.secret,
            striped=self.found().startswith("sensor"),
            lit0=bright,
        )
        self.mesh["print"].draw()

    def draw_engine(self, vp, mirror):
        for i in range(max(0, self.chosen - 1), min(len(self.names), self.chosen + 2)):
            me = i == self.chosen
            if mirror and not me:
                continue
            d = ease((self.now - self.dive) / 0.7) if me and self.dive is not None else 0
            slide = (1 - ease(self.age(self.arrive) / 1.4 - 0.12 * (i - max(0, self.chosen - 1)))) * -16
            m = place(
                (self.bay_x(i) + slide, 0, 0), HALL, math.sin(self.now * 0.25) * 0.10 if me and self.lively else 0
            )
            paint = np.array(PAINTS[i % 5])
            if d < 0.98:
                self.draw_one_engine(
                    vp,
                    m,
                    paint * (1.7 if me else 0.8) * (1 - d),
                    1 if me else 0.12,
                    0,
                    self.turn if me else i * 1.0,
                    self.xray if me else 0.0,
                )
            if d > 0:
                self.draw_one_engine(vp, m, paint, 1, d, self.turn)
            if me and d < 0.5 and self.end:
                self.draw_print(
                    vp,
                    place(
                        (self.bay_x(i) - 4.55, 1.85, 0.2),
                        0.62,
                        math.sin(self.now * 0.6 + i) * 0.35 if self.lively else 0,
                    ),
                    self.end * ease(self.age(self.arrive) / 3),
                    1.1,
                )

    def draw_lab(self, vp, mirror):
        g, mesh = self.gl, self.mesh
        v = self.value(self.t)
        wrong = self.found().startswith("sensor")
        tilt = self.drift * 0.30 * (1 + 0.06 * math.sin(self.now * 5))
        lit = {"paint": WHITE, "lamp": 1, "ghost": 0}
        self.use("solid", vp, glow=NONE, **lit)
        mesh["rings"].draw()
        self.put("solid", "Mo", place((SENSOR_X, 0, 0), 1, 0, -tilt))
        self.put("solid", "glow", mix(np.array(ICE), np.array(HOT), max(self.drift, float(wrong))))
        mesh["sensor"].draw()
        self.use("cell", vp, dead=self.dead)
        mesh["comb"].draw()
        if self.end:
            self.draw_print(vp, place(PRINT_AT), self.t)
            if not mirror:
                self.cable(PRINT_AT + spiral(self.t, self.hours[0], self.end), self.drift * 0.30)
            self.use("wire", vp, col=HOT if self.alarm() and v and v > self.usual else ICE)
            mesh["wire"].draw()
        if self.file_at is not None:
            self.use(
                "tile", vp, go=clamp((self.age(self.file_at) - 1.5) / 2.6), born=ease(self.age(self.file_at) / 1.1)
            )
            mesh["tiles"].draw()
        true = (
            v if self.secret or self.kind < 2 else self.value(self.t, self.clean)
        )  # a broken sensor does not change the real gas
        g.glEnable(BLEND)
        g.glDepthMask(0)
        g.glBlendFunc(SRC_ALPHA, INV_ALPHA)
        self.use(
            "gas",
            vp,
            leak=clamp(0.045 * (1 if true is None else true), 0.015, 0.7),
            px=self.height_px / math.tan(self.angle / 2) / 2,
        )
        mesh["gas"].draw()
        g.glBlendFunc(ONE, ONE)
        self.use("glass", vp, tint=(0.10, 0.32, 0.38), amt=1, left=-9.5)
        mesh["shell"].draw()
        if self.ice > 0.01:
            for k, x in (
                ("tint", (0.45, 1, 1.25)),
                ("amt", 1.5),
                ("left", -99),
                ("Mo", place((SENSOR_X, 0.05, 0), self.ice, 0.2)),
            ):
                self.put("glass", k, x)
            mesh["ice"].draw()
        if self.drift > 0.01:
            for k in range(3):  # ghosts of the sensor float away, like its reading
                q = (self.now * 0.35 + k / 3) % 1
                self.use(
                    "solid",
                    vp,
                    **{**lit, "ghost": self.drift * (1 - q) * 1.1},
                    glow=NONE,
                    Mo=place((SENSOR_X + q * 1.1, q * 1.25, 0), 1, 0, -tilt - q * 0.35),
                )
                mesh["sensor"].draw()
        self.glass(False)
        if self.crate > 0.01:
            self.draw_crate(vp)

    def draw_crate(self, vp):
        self.gl.glActiveTexture(0x84C0)
        self.ask.bind()
        self.use("flat", vp, mode=1, a=1, col=WHITE)
        middle, half, q = np.array([0.65, -0.05, 0]), (3.25, 2.05, 1.95), 1 - ease(self.crate)
        for n, ry, rx, w, h in (
            ((0, 0, 1), 0, 0, 0, 1),
            ((0, 0, -1), math.pi, 0, 0, 1),
            ((1, 0, 0), math.pi / 2, 0, 2, 1),
            ((-1, 0, 0), -math.pi / 2, 0, 2, 1),
            ((0, 1, 0), 0, -math.pi / 2, 0, 2),
            ((0, -1, 0), 0, math.pi / 2, 0, 2),
        ):
            at = middle + np.array(n) * (np.array(half) + q * 9) + (0, q * q * 3, 0)
            self.put(
                "flat", "Mo", place(at, 1, ry + q * 2.5, q * 1.7, rx + q * 2) @ place((0, 0, 0), (half[w], half[h], 1))
            )
            self.mesh["pane"].draw()

    def cable(self, pen, tilt):
        a = np.array([SENSOR_X + math.sin(tilt) * 1.28, math.cos(tilt) * 1.28, 0])
        b, c = np.array([SENSOR_X + 0.5 + tilt, 2.9, 0.1]), np.array([mix(SENSOR_X, pen[0], 0.75), 2.7, 0.5])
        k = np.linspace(0, 1, 66)[:, None]
        m = 1 - k
        p = m**3 * a + 3 * m * m * k * b + 3 * m * k * k * c + k**3 * pen
        s = np.cross(np.gradient(p, axis=0), self.eye - p)
        s *= 0.017 / np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-9)
        self.mesh["wire"].load(np.stack([np.hstack([p - s, k]), np.hstack([p + s, k])], 1).reshape(-1, 4))

    def draw_trip(self, vp, _):
        if not self.end:
            return
        up = ease(self.unrolled * 1.6 - 0.6)
        self.use("hill", vp, now=self.t, rise=up, show=not self.secret, striped=self.found().startswith("sensor"))
        self.mesh["hill"].draw()
        if self.unrolled < 0.999:
            self.draw_print(vp, place((4.6, 2.7, 0)), self.t, 1, self.unrolled)
        if up <= 0.5:
            return
        self.draw_one_engine(
            vp,
            place((self.line_x(self.t), self.car_y, 0), 0.16, 0, self.car_slope),
            np.array(PAINTS[self.chosen % 5]) * 1.5,
            1,
            0,
            self.line_x(self.t) * 8,
        )
        for h, size, glow in (
            (self.r["split_h"], 2, (0.8, 1.5, 1.6)),
            (None if self.secret else self.fault_h, 2.5, AMBER),
        ):
            if h is not None:
                self.use(
                    "solid",
                    vp,
                    Mo=place((self.line_x(h), 0, 0), (up - 0.5) * size),
                    glow=glow,
                    paint=WHITE,
                    ghost=0,
                    lamp=1,
                )
                self.mesh["gate"].draw()
        self.glass(True)
        self.use(
            "flat",
            vp,
            Mo=place((0, float(rise(self.usual)), 0), (9.2, 1.9, 1), 0, 0, -math.pi / 2),
            mode=3,
            col=(0.16, 0.62, 0.70),
            a=0.16,
        )
        self.gl.glBlendFunc(SRC_ALPHA, ONE)
        self.mesh["pane"].draw()
        self.glass(False)

    def draw_heat(self, vp, _):
        if not self.end:
            return
        t, up = self.r["temperature"], ease(self.age(self.arrive) / 1.6)

        def high(q):
            return max(0.02, clamp(q / 100)) * 3 * up + 0.01

        for i, (b, a) in enumerate(zip(self.r["before"], self.r["after"])):
            x, c = (i - (len(t) - 1) / 2) * 0.98, i / (len(t) - 1)
            if np.isfinite(a):
                self.use(
                    "solid", vp, Mo=place((x, 0, 0), (0.40, high(a), 0.40)), glow=NONE, paint=WHITE, ghost=0, lamp=1
                )
                self.mesh["hex"].draw()
            if np.isfinite(b):
                self.glass(True)
                self.use(
                    "glass",
                    vp,
                    Mo=place((x, 0, 0), (0.54, high(b), 0.54)),
                    tint=mix(np.array([0.12, 0.8, 1]), np.array([1.2, 0.45, 0.12]), c),
                    amt=1.7,
                    left=-99,
                )
                self.mesh["hex"].draw()
                self.glass(False)

    def draw_card(self, vp, _):
        if not self.end:
            return
        k = ease(self.age(self.arrive) / 1.5)
        m = place(
            (1.55, 0.05 + (1 - k) * 5 + (math.sin(self.now) * 0.05 if self.lively else 0), 0),
            1,
            self.pointer[0] * 0.45 + self.orbit[0] + (1 - k) * 7,
            0,
            self.pointer[1] * 0.25,
        )
        self.use("solid", vp, Mo=m, paint=WHITE, ghost=0, lamp=1, glow=NONE)
        self.mesh["card"].draw()
        self.gl.glActiveTexture(0x84C0)
        self.card_face = self.card_face or self.texture(self.card_picture())
        self.card_face.bind()
        self.use("flat", vp, mode=2, a=1, col=WHITE, Mo=m @ place((0, 0, 0.052), (1.70, 2.29, 1)))
        self.mesh["pane"].draw()
        self.draw_print(vp, m @ place((0, 0.52, 0.075), 0.52), self.end * ease((self.age(self.arrive) - 1) / 1.8), 0.95)
