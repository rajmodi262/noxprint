"""The machines of the Power BI report that are cut open: valve train, injector, exhaust cleaning, turbo, cooler, pump, filter,
a V engine in slices, a lorry and the machine that cleans the rows. engines_to_powerbi.py runs this file after ship_engine.py,
whose shapes (box, lathe, pipe, ...) and materials it uses. All of it is an illustration, not a drawing of a real product."""

import math
import numpy as np
from mathutils import Matrix, Vector
from ship_engine import M, PARTS, bolts, box, frame, lathe, material, part, pipe, rod, solid, tube_faces

FRONT = (0, -1, 0)  # the camera looks from here
for k, v in {
    "copper": (10, (0.85, 0.36, 0.18), 1, 0.25, 0),
    "cut": (11, (0.95, 0.35, 0.16), 0, 0.5, 0),
    "ceramic": (12, (0.72, 0.60, 0.42), 0, 0.8, 0),
    "white": (13, (0.85, 0.87, 0.9), 0, 0.4, 0),
    "blue": (14, (0.10, 0.32, 0.85), 0, 0.35, 0.5),
    "soot": (15, (0.09, 0.085, 0.08), 0, 0.9, 0),
}.items():
    M[k] = material(k, *v[1:])


def section(at, axis, outline, mat, gap=110, where=0, seg=56, face="cut", edge=True):
    """A closed outline of (distance, radius) turned round the axis, with a piece of `gap` degrees cut out.
    where: the middle of the missing piece, 0 is the side of the camera, 90 is up (or to the right for an upright axis)."""
    w = Vector(axis).normalized()
    u = Vector(FRONT) if abs(w.y) < 0.9 else Vector((0, 0, 1))
    side = w.cross(u)
    if abs(w.x) > 0.9:
        side = Vector((0, 0, 1))
    m, full = len(outline), gap <= 0
    angles = np.radians(np.linspace(where + gap / 2, where + 360 - gap / 2, seg + 1)[: seg if full else seg + 1])
    v = [Vector(at) + w * h + (u * math.cos(a) + side * math.sin(a)) * r for a in angles for h, r in outline]
    n = len(angles)
    f = [
        (i * m + j, ((i + 1) % n) * m + j, ((i + 1) % n) * m + (j + 1) % m, i * m + (j + 1) % m)
        for i in range(n if full else n - 1)
        for j in range(m)
    ]
    solid(v, f, mat)
    if not full:
        for k in (0, n - 1):
            solid(v[k * m : k * m + m], [tuple(range(m))], face)


def spring(at, axis, r, wire, turns, length, mat="steel"):
    q = frame(axis)
    t = np.linspace(0, turns * 2 * math.pi, int(turns * 14))
    line = [Vector(at) + q @ Vector((r * math.cos(a), r * math.sin(a), length * a / t[-1])) for a in t]
    pipe(line, wire, mat, 8, 2)


def blades(at, n, inner, outer, wrap, thick, mat, sign=1, worn=()):
    """Curved blades on a shaft along x. inner and outer: (x, radius) from the front to the back of the blade."""
    inner, outer, k = np.array(inner), np.array(outer), np.linspace(0, 1, 9)

    def line(p):
        return np.array([np.interp(k, np.linspace(0, 1, len(p)), p[:, i]) for i in (0, 1)]).T

    a, b = line(inner), line(outer)
    for i in range(n):
        tip = b if i not in worn else a + (b - a) * (0.45 + 0.35 * np.abs(np.sin(k * 9 + i)))[:, None]
        v = []
        for side in (-1, 1):
            for row, width in ((a, 1.0), (tip, 0.45)):
                for (x, r), s in zip(row, k):
                    t = 2 * math.pi * i / n + sign * wrap * s**1.4 + side * thick * width / max(r, 0.05)
                    v.append((at[0] + x, at[1] + r * math.cos(t), at[2] + r * math.sin(t)))
        m = len(k)
        f = [(j, j + 1, m + j + 1, m + j) for j in range(m - 1)] + [
            (2 * m + j, 3 * m + j, 3 * m + j + 1, 2 * m + j + 1) for j in range(m - 1)
        ]
        f += [(m + j, m + j + 1, 3 * m + j + 1, 3 * m + j) for j in range(m - 1)]
        f += [(0, m, 3 * m, 2 * m), (m - 1, 3 * m - 1, 4 * m - 1, 2 * m - 1)]
        solid(v, f, mat)


def honeycomb(x0, x1, r, z, n, mat, skin="steel"):
    """A round catalyst brick along x with real channels. The upper quarter at the front is cut away."""
    step, wall = 2 * r / n, 0.07 * 2 * r / n
    length, mid = x1 - x0, (x0 + x1) / 2
    for i in range(n + 1):
        a = -r + i * step
        half = math.sqrt(max(0, r * r - a * a))
        if half < step / 2:
            continue
        # walls that lie flat: y from -half to half, the part with y < 0 is missing above the middle
        y0 = 0 if a > 0.01 else -half
        box((mid, (y0 + half) / 2, z + a), (length, half - y0, wall), mat, 0)
        z1 = 0 if a < -0.01 else half
        box((mid, a, z + (z1 - half) / 2), (length, wall, z1 + half), mat, 0)
    section((x0, 0, z), (1, 0, 0), [(0, r), (0, r + 0.035), (length, r + 0.035), (length, r)], skin, 90, 45)


def snail(at, x, r0, grow, r, mat, turn, way=1, open_front=True):
    """The spiral housing round a wheel: a pipe that gets wider. The side towards the camera is left open."""
    v, rows, seg = [], 40, 22
    for k in np.linspace(0, 1, rows):
        a, big, size = math.radians(turn + way * 340 * k), r0 + (grow + r) * k, r * (0.42 + 0.58 * k)
        for b in np.linspace(-0.2 * math.pi, 1.35 * math.pi, seg) if open_front else np.linspace(0, 2 * math.pi, seg):
            rr = big + size * math.cos(b)
            v.append((at[0] + x + size * math.sin(b), at[1] + rr * math.cos(a), at[2] + rr * math.sin(a)))
    f = [(i * seg + j, i * seg + j + 1, (i + 1) * seg + j + 1, (i + 1) * seg + j) for i in range(rows - 1) for j in range(seg - 1)]  # fmt: skip
    solid(v, f, mat)


# ---------- ship: valves, cam and injector of one cylinder at x = 0; the report places six copies
def valve_train():
    for name, y, mat in (("valve_in", -0.15, "steel"), ("valve_out", 0.15, "hot")):
        part(name)
        for x in (-0.11, 0.11):
            lathe((x, y, 2.60), (0, 0, 1), [(0, 0.088), (0.018, 0.09), (0.05, 0.035), (0.09, 0.016), (0.60, 0.016)], mat, 20)  # fmt: skip
            lathe((x, y, 3.17), (0, 0, 1), [(0, 0.06), (0.025, 0.06)], "steel", 16)
        box((0, y, 3.23), (0.30, 0.05, 0.05), "cast", 0.012)
    part("springs")
    for y in (-0.15, 0.15):
        for x in (-0.11, 0.11):
            spring((x, y, 2.96), (0, 0, 1), 0.05, 0.010, 5, 0.21, "brass")
    for side, x, y1 in (("in", -0.10, -0.15), ("out", 0.10, 0.15)):  # each valve pair has its own rocker and rod
        part(f"rocker_{side}")
        rod((x - 0.12, -0.30, 3.27), (x + 0.12, -0.30, 3.27), 0.032, "steel")
        box((x, (y1 - 0.42) / 2, 3.28), (0.055, y1 + 0.42, 0.06), "cast", 0.02)
        part(f"pushrod_{side}")
        rod((x, -0.46, 1.86), (x, -0.42, 3.25), 0.017, "steel", 10)
        lathe((x, -0.46, 1.80), (0, 0, 1), [(0, 0.045), (0.10, 0.045)], "steel", 14)
    part("cam")
    rod((-0.37, -0.46, 1.66), (0.37, -0.46, 1.66), 0.055, "steel")
    for x, a in ((-0.10, 0.0), (0.10, 1.9)):
        ring_ = [(0.085 + 0.065 * max(0, math.cos(b)) ** 3, b) for b in np.arange(36) * math.pi / 18]
        v = [(x + s, -0.46 + r * math.cos(b + a), 1.66 + r * math.sin(b + a)) for s in (-0.05, 0.05) for r, b in ring_]
        solid(v, tube_faces(2, 36), "cast", 0.006, 1)
    part("nozzle")
    lathe((0, 0, 2.57), (0, 0, 1), [(0, 0.012), (0.05, 0.028), (0.25, 0.034), (0.27, 0.055), (0.70, 0.055), (0.72, 0.035), (0.86, 0.035)], "brass", 18)  # fmt: skip
    part("liner")
    section((0, 0, 1.70), (0, 0, 1), [(0, 0.262), (0, 0.30), (0.86, 0.30), (0.86, 0.335), (0.92, 0.335), (0.92, 0.262)], "steel", 150)  # fmt: skip


# ---------- an injector, cut open. The tip points down at z = 0
HOLES = 8


def injector():
    up = (0, 0, 1)
    part("nozzle")
    section((0, 0, 0), up, [(0, 0), (0, 0.13), (0.10, 0.22), (0.30, 0.30), (1.55, 0.30), (1.62, 0.42), (2.30, 0.42), (2.30, 0.17), (1.28, 0.17), (1.18, 0.25), (0.96, 0.25), (0.84, 0.165), (0.36, 0.165), (0.20, 0.07), (0.10, 0)], "steel")  # fmt: skip
    part("nut")
    section(
        (0, 0, 0), up, [(1.50, 0.44), (1.50, 0.52), (1.62, 0.58), (3.00, 0.58), (3.00, 0.45), (1.70, 0.45)], "black"
    )
    part("body")
    section((0, 0, 0), up, [(2.32, 0.17), (2.32, 0.43), (3.02, 0.43), (3.04, 0.60), (4.15, 0.60), (4.30, 0.74), (5.42, 0.74), (5.52, 0.64), (5.52, 0.46), (4.42, 0.46), (4.42, 0.12), (3.92, 0.12), (3.92, 0.29), (2.60, 0.29), (2.60, 0.17)], "cast")  # fmt: skip
    for z in (3.2, 3.36, 3.52):
        section((0, 0, z), up, [(0, 0.60), (0, 0.625), (0.08, 0.625), (0.08, 0.60)], "rubber", 110, 0, 56, "rubber")
    part("needle")
    lathe((0, 0, 0.21), up, [(0, 0.02), (0.14, 0.12), (0.66, 0.125), (0.78, 0.155), (2.36, 0.155), (2.40, 0.23), (2.50, 0.23), (2.52, 0.08), (4.30, 0.075), (4.31, 0.36), (4.40, 0.36), (4.41, 0.06), (4.5, 0.06)], "steel", 40)  # fmt: skip
    part("spring")
    spring((0, 0, 2.74), up, 0.20, 0.036, 8, 1.16, "brass")
    part("core")
    section((0, 0, 4.72), up, [(0, 0.13), (0, 0.27), (0.68, 0.27), (0.68, 0.13)], "black")
    part("coil")
    for i in range(9):
        for r in (0.315, 0.385):
            c = [(4.755 + i * 0.075 + 0.034 * math.sin(a), r + 0.034 * math.cos(a)) for a in np.arange(8) * math.pi / 4]
            section((0, 0, 0), up, c, "copper", 112, 0, 44, "copper")
    part("fuel")  # the way of the fuel, drilled through the wall
    s, c = 0.36 * math.sin(math.radians(57)), -0.36 * math.cos(math.radians(57))
    pipe([(1.75, 0, 3.95), (0.95, -0.02, 3.95), (s * 1.35, c, 3.92), (s, c, 3.6), (s, c, 2.5), (s * 0.95, c * 0.95, 1.9), (0.20, -0.12, 1.14)], 0.042, "lamp", 12)  # fmt: skip
    part("inlet")
    section((0.66, 0, 3.95), (1, 0, 0), [(0, 0.06), (0, 0.17), (0.42, 0.17), (0.50, 0.12), (0.95, 0.12), (0.95, 0.06)], "steel", 110)  # fmt: skip
    lathe((0.84, 0, 3.95), (1, 0, 0), [(0, 0.10), (0, 0.225), (0.24, 0.225), (0.24, 0.10)], "brass", 6)
    part("plug")
    lathe((0, 0, 5.52), up, [(0, 0.62), (0.10, 0.60), (0.16, 0.42)], "black", 40)
    box((0, 0.05, 5.84), (0.62, 0.46, 0.40), "black", 0.08)
    for x in (-0.15, 0.15):
        box((x, 0.05, 6.10), (0.07, 0.03, 0.22), "brass", 0.01)
    part("piston")
    section((0, 0, 0), up, [(-2.6, 0), (-2.6, 2.3), (-1.15, 2.3), (-1.15, 1.75), (-1.45, 1.62), (-1.72, 1.2), (-1.66, 0.7), (-1.30, 0.0)], "cast", 130, 0, 72)  # fmt: skip
    for z in (-1.42, -1.68, -1.94):
        section((0, 0, z), up, [(0, 2.28), (0, 2.34), (0.12, 2.34), (0.12, 2.28)], "steel", 131, 0, 72, "steel")
    for i in range(HOLES):  # one spray for each hole
        part(f"spray{i + 1}")
        a = 2 * math.pi * (i + 0.5) / HOLES
        way = Vector((math.sin(a), -math.cos(a), -0.42)).normalized()
        lathe(way * 0.12 + Vector((0, 0, 0.12)), way, [(0, 0.014), (0.25, 0.04), (0.8, 0.12), (1.35, 0.21), (1.62, 0.22), (1.75, 0.12)], "lamp", 18)  # fmt: skip


# ---------- cleaning of the exhaust: the gas goes from left to right
def exhaust():
    z, along = 1.7, (1, 0, 0)

    def can(x0, x1, r):
        return section((0, 0, z), along, [(x0 - 0.55, 0.44), (x0, r), (x1, r), (x1 + 0.55, 0.44), (x1 + 0.55, 0.38), (x1, r - 0.06), (x0, r - 0.06), (x0 - 0.55, 0.38)], "steel", 90, 45)  # fmt: skip

    part("pipe_in")
    pipe(
        [(-7.2, 0, z + 1.5), (-6.7, 0, z + 1.35), (-6.3, 0, z + 0.5), (-5.9, 0, z + 0.06), (-5.35, 0, z)],
        0.40,
        "hot",
        30,
        flange="cast",
    )
    part("can")
    can(-4.75, -1.95, 1.06)
    can(1.35, 4.25, 1.06)
    for x in (-4.5, -2.2, 1.6, 4.0):
        section(
            (x - 0.05, 0, z), along, [(0, 1.06), (0, 1.11), (0.10, 1.11), (0.10, 1.06)], "black", 90, 45, 56, "black"
        )
        box((x, 0, 0.42), (0.16, 1.5, 0.42), "cast", 0.04)
    for y in (-0.72, 0.72):
        box((0, y, 0.12), (10.6, 0.16, 0.24), "black", 0.03)
    part("oxidizer")
    honeycomb(-4.55, -3.85, 0.98, z, 18, "copper")
    part("filter")
    honeycomb(-3.6, -2.1, 0.98, z, 18, "soot")
    part("mixer")
    section((0, 0, z), along, [(-1.42, 0.38), (-1.42, 0.44), (0.80, 0.44), (0.80, 0.38)], "steel", 130, 30)
    blades((0.10, 0, z), 8, [(0, 0.05), (0.26, 0.05)], [(0, 0.37), (0.26, 0.37)], 0.7, 0.008, "steel")
    part("doser")
    lathe((-0.72, 0, z + 0.42), (0, 0, 1), [(0, 0.10), (0.08, 0.16), (0.16, 0.16), (0.17, 0.11), (0.62, 0.11), (0.64, 0.17), (0.86, 0.17), (0.88, 0.08)], "cast", 28)  # fmt: skip
    box((-0.72, 0.22, z + 1.16), (0.20, 0.30, 0.18), "black", 0.03)
    pipe(
        [(-0.72, 0, z + 1.28), (-0.72, 0.1, z + 1.75), (-0.2, 0.7, z + 1.85), (0.2, 1.5, z + 1.2), (0.3, 1.9, z)],
        0.055,
        "blue",
        14,
    )
    part("tank")
    box((0.35, 2.15, 0.85), (2.1, 0.85, 1.45), "blue", 0.16, 4)
    lathe((0.95, 2.15, 1.55), (0, 0, 1), [(0, 0.20), (0.10, 0.20), (0.12, 0.23), (0.24, 0.23)], "black", 24)
    part("spray")
    lathe((-0.72, 0, z + 0.36), (0.55, 0, -1), [(0, 0.02), (0.3, 0.12), (0.62, 0.22), (0.72, 0.16)], "white", 22)
    part("catalyst1")
    honeycomb(1.55, 2.65, 0.98, z, 22, "ceramic")
    part("catalyst2")
    honeycomb(2.95, 4.05, 0.98, z, 22, "ceramic")
    part("pipe_out")
    pipe(
        [(4.85, 0, z), (5.5, 0, z + 0.02), (6.0, 0, z + 0.35), (6.25, 0, z + 1.0), (6.3, 0, z + 2.3)],
        0.40,
        "steel",
        30,
        flange="cast",
    )
    for name, x in (("sensor_in", -1.62), ("sensor_out", 5.15)):
        part(name)
        for h, r, m, seg in ((0.30, 0.07, "steel", 14), (0.44, 0.12, "steel", 20), (0.52, 0.17, "brass", 6), (0.70, 0.10, "steel", 20), (1.0, 0.06, "rubber", 14)):  # fmt: skip
            lathe((x, 0, z + h), (0, 0, 1), [(0, r), (0.18, r)], m, seg)
        pipe(
            [(x, 0, z + 1.15), (x, 0.05, z + 1.45), (x + 0.15, 0.5, z + 1.6), (x + 0.2, 0.9, z + 1.3)],
            0.035,
            "rubber",
            10,
        )
        box((x + 0.2, 0.95, z + 1.1), (0.42, 0.22, 0.5), "black", 0.05)


# ---------- the four parts that were really damaged on the test engine, each cut open round its own middle
def turbo_open():
    along = (1, 0, 0)
    part("turbo_case")
    snail((0, 0, 0), -0.62, 0.74, 0.20, 0.30, "hot", -90, 1)
    snail((0, 0, 0), 0.70, 0.78, 0.22, 0.30, "steel", 90, -1)
    section((0, 0, 0), along, [(-0.36, 0.16), (-0.36, 0.62), (-0.24, 0.62), (-0.18, 0.34), (0.26, 0.34), (0.32, 0.66), (0.44, 0.66), (0.44, 0.16)], "cast", 120, 30)  # fmt: skip
    section((0, 0, 0), along, [(-1.42, 0.50), (-1.42, 0.58), (-0.92, 0.50), (-0.92, 0.44)], "hot", 120, 30)
    section((0, 0, 0), along, [(1.06, 0.46), (1.06, 0.52), (1.50, 0.62), (1.50, 0.55)], "steel", 120, 30)
    bolts((-0.30, 0, 0), (-1, 0, 0), 0.56, 12, 0.026)
    bolts((0.38, 0, 0), along, 0.60, 12, 0.026)
    part("turbo_wheel")
    rod((-0.95, 0, 0), (1.22, 0, 0), 0.075, "steel")
    lathe((-0.40, 0, 0), (-1, 0, 0), [(0, 0.56), (0.04, 0.56), (0.12, 0.30), (0.32, 0.16), (0.56, 0.12), (0.62, 0.07)], "hot", 40)  # fmt: skip
    lathe(
        (0.48, 0, 0),
        along,
        [(0, 0.60), (0.03, 0.60), (0.12, 0.34), (0.34, 0.18), (0.62, 0.13), (0.70, 0.06)],
        "steel",
        40,
    )
    blades(
        (0, 0, 0),
        14,
        [(0.60, 0.34), (0.82, 0.18), (1.08, 0.13)],
        [(0.52, 0.60), (0.80, 0.52), (1.08, 0.44)],
        1.1,
        0.009,
        "steel",
        -1,
    )
    for name, worn in (("turbine_good", ()), ("turbine_worn", (1, 2, 5, 8, 9))):
        part(name)
        blades((0, 0, 0), 11, [(-0.52, 0.30), (-0.72, 0.16), (-0.94, 0.12)], [(-0.45, 0.56), (-0.70, 0.50), (-0.94, 0.42)], 0.9, 0.013, "brass", 1, worn)  # fmt: skip


def cooler_open():
    part("cooler_case")
    for z in (-0.72, 0.72):
        box((0, 0, z), (2.3, 1.2, 0.08), "cast", 0.02)
    box((0, 0.58, 0), (2.3, 0.06, 1.4), "cast", 0.01)
    for x in (-1.17, 1.17):
        box((x, 0.05, 0), (0.07, 1.1, 1.4), "cast", 0.01)
        section((x, 0, 0), (math.copysign(1, x), 0, 0), [(0, 0.48), (0, 0.54), (0.30, 0.32), (0.55, 0.28), (0.55, 0.22), (0.30, 0.26)], "steel", 110, 45)  # fmt: skip
    part("cooler_tubes")
    for i in range(6):
        for j in range(3):
            y, z = -0.36 + j * 0.30, -0.55 + i * 0.22
            rod((-1.12, y, z), (1.12, y, z), 0.05, "copper", 14)
    part("cooler_fins")
    for i in range(42):
        box((-1.06 + i * 0.0517, 0.06, 0), (0.008, 0.98, 1.34), "steel", 0)
    part("cooler_dirt")  # dirt between the fins
    rng = np.random.default_rng(4)
    for _ in range(300):
        x, z, r = rng.uniform(-1.05, 1.05), rng.uniform(-0.65, 0.65), rng.uniform(0.02, 0.055)
        lathe((x, -0.43, z), (0, -1, 0), [(0, r), (0.03, r * 0.8), (0.05, r * 0.2)], "soot", 8)


def pump_open():
    along = (1, 0, 0)
    part("pump_case")
    snail((0, 0, 0), -0.02, 0.80, 0.20, 0.27, "brass", -90, 1)
    section(
        (0, 0, 0),
        along,
        [(0.22, 0.10), (0.22, 0.86), (0.34, 0.86), (0.40, 0.40), (1.0, 0.34), (1.0, 0.10)],
        "cast",
        110,
        30,
    )
    lathe(
        (1.0, 0, 0), along, [(0, 0.50), (0.1, 0.50), (0.12, 0.44), (1.0, 0.44), (1.02, 0.40), (1.1, 0.40)], "black", 36
    )
    for a in np.arange(20) * math.pi / 10:
        box((1.56, 0.45 * math.cos(a), 0.45 * math.sin(a)), (0.86, 0.02, 0.06), "black", 0, 1, (a, 0, 0))
    part("pump_wheel")
    rod((-0.26, 0, 0), (1.05, 0, 0), 0.08, "steel")
    lathe((0.10, 0, 0), along, [(0, 0.72), (0.06, 0.72), (0.07, 0.2), (0.14, 0.14)], "brass", 44)
    blades((0.10, 0, 0), 6, [(0, 0.16), (0, 0.16)], [(-0.02, 0.70), (-0.20, 0.56)], 0.5, 0.02, "brass")
    for i in range(6):  # blades bent backwards
        v, k = [], np.linspace(0, 1, 10)
        for side in (-1, 1):
            for x in (0.10, -0.16):
                for s in k:
                    r, t = 0.15 + 0.56 * s, math.pi * i / 3 + 1.25 * s + side * 0.016 / (0.15 + 0.56 * s)
                    v.append((x, r * math.cos(t), r * math.sin(t)))
        m = len(k)
        f = [(j, j + 1, m + j + 1, m + j) for j in range(m - 1)] + [
            (2 * m + j, 3 * m + j, 3 * m + j + 1, 2 * m + j + 1) for j in range(m - 1)
        ]
        f += [(m + j, m + j + 1, 3 * m + j + 1, 3 * m + j) for j in range(m - 1)] + [
            (m - 1, 2 * m - 1, 4 * m - 1, 3 * m - 1)
        ]
        solid(v, f, "brass")


def filter_open():
    along = (1, 0, 0)
    part("filter_case")
    section(
        (0, 0, 0),
        along,
        [(-1.0, 0.30), (-1.0, 0.98), (-0.94, 0.98), (-0.94, 0.36), (-0.60, 0.34), (-0.60, 0.30)],
        "paint",
        110,
        30,
    )
    section((0, 0, 0), along, [(0.94, 0.0), (0.94, 0.98), (1.0, 0.98), (1.06, 0.60), (1.06, 0.0)], "paint", 110, 30)
    lathe(
        (-1.0, 0, 0),
        (-1, 0, 0),
        [(0, 0.36), (0.04, 0.36), (0.05, 0.32), (0.6, 0.32), (0.6, 0.28), (0, 0.28)],
        "steel",
        36,
    )
    n, v = 46, []  # the folded paper, open at the front and above
    angles = np.radians(np.linspace(85, 335, 2 * n + 1))
    for x in (-0.94, 0.94):
        for j, a in enumerate(angles):
            r = 0.90 if j % 2 else 0.58
            v.append((x, -r * math.cos(a), r * math.sin(a)))
    part("filter_folds")
    m = 2 * n + 1
    solid(v, [(j, j + 1, m + j + 1, m + j) for j in range(m - 1)], "ceramic")
    for x in (-0.5, 0, 0.5):
        section((x, 0, 0), along, [(0, 0.55), (0, 0.575), (0.03, 0.575), (0.03, 0.55)], "steel", 110, 30, 56, "steel")
    part("filter_dirt")
    rng = np.random.default_rng(7)
    for _ in range(260):
        a, x, r = math.radians(rng.uniform(88, 332)), rng.uniform(-0.9, 0.9), rng.uniform(0.02, 0.06)
        d = Vector((0, -math.cos(a), math.sin(a)))
        lathe(Vector((x, 0, 0)) + d * rng.uniform(0.80, 0.90), d, [(0, r), (0.04, r * 0.8), (0.06, r * 0.2)], "soot", 7)


# ---------- an engine in slices: the report puts as many slices in a row as the chosen type has
def vee():
    z, step = 1.5, 1.0

    def bank(name, angle, make):
        part(name)
        k = len(PARTS[name])
        make()
        turn = (
            Matrix.Translation((0, 0, z))
            @ Matrix.Rotation(math.radians(angle), 4, "X")
            @ Matrix.Translation((0, 0, -z))
        )
        for o in PARTS[name][k:]:
            o.data.transform(turn)

    def liner():
        box((0, 0, z + 1.05), (0.98, 0.78, 0.95), "paint", 0.05)
        for x in (-0.40, 0.40):
            box((x, -0.40, z + 1.05), (0.05, 0.05, 0.80), "paint", 0.015)

    def head():
        box((0, 0, z + 1.63), (0.90, 0.80, 0.20), "cast", 0.03)
        box((0, 0, z + 1.86), (0.84, 0.70, 0.26), "paint", 0.07, 3)
        lathe((0, 0, z + 1.98), (0, 0, 1), [(0, 0.11), (0.05, 0.11), (0.06, 0.05), (0.18, 0.05)], "steel", 18)
        for a in (-0.33, 0.33):
            for b in (-0.30, 0.30):
                rod((a, b, z + 1.95), (a, b, z + 2.03), 0.035, "steel", 6)
        pipe([(0.2, -0.36, z + 1.66), (0.2, -0.50, z + 1.62), (0.2, -0.56, z + 1.40)], 0.028, "brass", 10)

    bank("liner_l", 45, liner)
    bank("liner_r", -45, liner)
    bank("liner_i", 0, liner)
    bank("head_l", 45, head)
    bank("head_r", -45, head)
    bank("head_i", 0, head)
    for name, wide in (("case_v", 1.75), ("case_i", 1.25)):
        part(name)
        box((0, 0, z - 0.05), (step, wide, 1.15), "paint", 0.04)
        box((0, 0, z - 0.82), (step, wide * 0.72, 0.46), "paint", 0.05)
        for s in (-1, 1):
            lathe(
                (0, s * wide / 2, z - 0.02),
                (0, s, 0),
                [(0, 0.33), (0.05, 0.33), (0.08, 0.28), (0.09, 0.15), (0.11, 0.14)],
                "cast",
                32,
            )
            bolts((0, s * (wide / 2 + 0.055), z - 0.02), (0, s, 0), 0.30, 10, 0.02)
            box((0.5, s * (wide / 2 + 0.01), z - 0.05), (0.07, 0.06, 1.1), "paint", 0.015)
    part("valley")  # air pipe and exhaust pipes between the banks
    rod((-0.5, 0, z + 1.12), (0.5, 0, z + 1.12), 0.22, "steel", 28)
    for s in (-1, 1):
        rod((-0.5, s * 0.36, z + 1.72), (0.5, s * 0.36, z + 1.72), 0.17, "hot", 26)
        pipe([(0, s * 0.82, z + 1.50), (0, s * 0.62, z + 1.60), (0, s * 0.40, z + 1.70)], 0.09, "hot", 14)
        lathe((-0.5, s * 0.36, z + 1.72), (1, 0, 0), [(0, 0.20), (0.05, 0.20)], "steel", 26)
    part("side")  # pipes of the engine in line
    rod((-0.5, 0.62, z + 1.40), (0.5, 0.62, z + 1.40), 0.17, "hot", 26)
    rod((-0.5, -0.62, z + 1.35), (0.5, -0.62, z + 1.35), 0.15, "steel", 26)
    for s, m in ((1, "hot"), (-1, "steel")):
        pipe([(0, s * 0.38, z + 1.60), (0, s * 0.52, z + 1.56), (0, s * 0.60, z + 1.44)], 0.08, m, 14)
    for x in (-0.35, 0.35):
        box((x, 0, 0.12), (0.12, 1.9, 0.24), "black", 0.02)
    part("rails")
    for y in (-0.72, 0.72):
        box((0, y, 0.12), (step, 0.16, 0.24), "black", 0.02)
    part("crank")
    rod((-0.5, 0, z), (0.5, 0, z), 0.13, "steel")
    rod((-0.30, 0, z + 0.25), (0.30, 0, z + 0.25), 0.11, "steel")
    for x in (-0.36, 0.36):
        box((x, 0, z + 0.07), (0.09, 0.30, 0.62), "cast", 0.04)
        box((x, 0, z - 0.28), (0.09, 0.56, 0.22), "cast", 0.04)
    part("front")  # looks to -x
    box((-0.22, 0, z + 0.05), (0.44, 1.65, 1.5), "cast", 0.08, 3)
    lathe((-0.44, 0, z), (-1, 0, 0), [(0, 0.40), (0.10, 0.48), (0.24, 0.48), (0.26, 0.30), (0.34, 0.30)], "black", 44)
    bolts((-0.70, 0, z), (-1, 0, 0), 0.22, 8, 0.03)
    for y in (-0.55, 0.55):
        lathe((-0.44, y, z + 0.55), (-1, 0, 0), [(0, 0.22), (0.12, 0.26), (0.30, 0.26), (0.36, 0.14)], "brass", 28)
        pipe(
            [(-0.62, y, z + 0.78), (-0.62, y, z + 1.0), (-0.35, y * 0.7, z + 1.25), (0.0, y * 0.5, z + 1.2)],
            0.085,
            "steel",
            16,
        )
    part("rear")  # looks to +x
    box((0.16, 0, z), (0.32, 1.8, 1.7), "cast", 0.10, 3)
    part("flywheel")
    lathe((0.32, 0, z), (1, 0, 0), [(0, 0.30), (0.02, 0.78), (0.04, 0.82), (0.20, 0.82), (0.22, 0.76), (0.23, 0.5), (0.16, 0.46), (0.16, 0.25), (0.28, 0.22)], "steel", 72)  # fmt: skip
    for a in np.arange(80) * math.pi / 40:
        box((0.44, 0.83 * math.cos(a), z + 0.83 * math.sin(a)), (0.12, 0.024, 0.035), "steel", 0, 1, (a, 0, 0))
    part("turbo")  # one for each bank, above the flywheel
    way = np.linspace(0, 1, 16)
    for mat, x, turn in (("hot", 0.05, 200), ("steel", 0.46, 20)):
        a = np.radians(turn + 320 * way)
        r = 0.20 + 0.10 * way
        pipe([(x, b * math.cos(c), z + 2.15 + b * math.sin(c)) for b, c in zip(r, a)], 0.07 + 0.07 * way, mat, 18, 3)
    lathe((0.10, 0, z + 2.15), (1, 0, 0), [(0, 0.20), (0.10, 0.13), (0.28, 0.13), (0.36, 0.22)], "cast", 28)
    lathe((0.55, 0, z + 2.15), (1, 0, 0), [(0, 0.24), (0.10, 0.17), (0.26, 0.19), (0.30, 0.34), (0.72, 0.34), (0.76, 0.28)], "steel", 36)  # fmt: skip
    pipe([(0.0, 0, z + 2.15), (-0.3, 0, z + 2.1), (-0.5, 0, z + 1.9), (-0.7, 0, z + 1.74)], 0.14, "hot", 20)


# ---------- a lorry and the gate of the workshop
def lorry():
    part("lorry")
    box((-0.45, 0, 1.28), (3.0, 1.06, 1.46), "paint", 0.04)
    for x in np.linspace(-1.85, 0.95, 9):
        box((x, 0, 1.28), (0.03, 1.09, 1.42), "paint", 0.008)
    for z in (0.56, 2.0):
        box((-0.45, 0, z), (3.04, 1.09, 0.05), "steel", 0.01)
    box((0.1, 0, 0.44), (4.2, 0.44, 0.12), "black", 0.02)
    box((1.62, 0, 1.02), (0.84, 1.00, 1.12), "white", 0.12, 3)
    box((1.52, 0, 1.72), (0.56, 0.92, 0.34), "white", 0.12, 3)
    box((2.03, 0, 1.24), (0.06, 0.84, 0.40), "glass", 0.03)
    box((1.74, 0, 1.26), (0.36, 1.02, 0.30), "glass", 0.03)
    box((2.08, 0, 0.50), (0.12, 1.04, 0.26), "black", 0.03)
    box((2.06, 0, 0.80), (0.05, 0.62, 0.28), "black", 0.01)
    for y in (-0.40, 0.40):
        box((2.13, y, 0.56), (0.06, 0.18, 0.10), "lamp", 0.02)
        box((-1.97, y, 0.50), (0.04, 0.16, 0.08), "red", 0.01)
        box((1.96, y * 1.45, 1.32), (0.08, 0.06, 0.26), "black", 0.02)
        rod((0.28, y * 1.15, 0.42), (0.92, y * 1.15, 0.42), 0.17, "steel", 20)
    rod((1.14, 0.40, 0.8), (1.14, 0.40, 2.1), 0.05, "steel", 12)
    for x in (1.58, 0.02, -1.05, -1.60):
        for y in (-0.43, 0.43):
            s = math.copysign(1, y)
            lathe(
                (x, y - s * 0.11, 0.27),
                (0, s, 0),
                [(0, 0.24), (0.03, 0.27), (0.19, 0.27), (0.22, 0.24), (0.22, 0.16)],
                "rubber",
                24,
            )
            lathe(
                (x, y + s * 0.08, 0.27), (0, s, 0), [(0, 0.16), (0.02, 0.16), (0.03, 0.05), (0.06, 0.05)], "steel", 16
            )


def gate():
    part("gate")
    for y in (-8.2, 8.2):
        box((0, y, 1.9), (0.9, 0.35, 3.8), "cast", 0.06)
    box((0, 0, 3.95), (1.0, 17.0, 0.5), "paint", 0.06)
    for y in np.linspace(-7.6, 7.6, 20):
        box((0.52, y, 3.95), (0.04, 0.5, 0.10), "lamp", 0.01)
        box((-0.52, y, 3.95), (0.04, 0.5, 0.10), "lamp", 0.01)


# ---------- the machine that cleans the rows: files in, views out
def plant():
    along = (1, 0, 0)
    part("hopper")
    v = [(x, y, z) for z, a, b in ((3.9, 1.15, 1.0), (3.5, 1.15, 1.0), (2.35, 0.34, 0.40), (2.0, 0.34, 0.40)) for x, y in ((-a, -b), (a, -b), (a, b), (-a, b))]  # fmt: skip
    v = [(x - 5.4, y, z) for x, y, z in v]
    solid(
        v,
        [(i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j) for i in range(3) for j in range(4)],
        "steel",
    )
    part("frame")
    for x in (-6.4, -4.4):
        for y in (-0.85, 0.85):
            box((x, y, 1.7), (0.12, 0.12, 3.4), "black", 0.02)
    for z in (3.95, 3.45):
        for y in (-1.03, 1.03):
            box((-5.4, y, z), (2.4, 0.07, 0.09), "cast", 0.02)
        for x in (-6.58, -4.22):
            box((x, 0, z), (0.07, 2.1, 0.09), "cast", 0.02)
    for x0, x1 in ((-5.9, -2.55), (0.35, 5.2)):  # two belts
        box(((x0 + x1) / 2, 0, 1.18), (x1 - x0, 0.92, 0.10), "rubber", 0.03)
        for y in (-0.52, 0.52):
            box(((x0 + x1) / 2, y, 1.20), (x1 - x0, 0.07, 0.20), "paint", 0.02)
        for x in np.arange(x0, x1 + 0.01, 0.42):
            rod((x, -0.48, 1.06), (x, 0.48, 1.06), 0.075, "steel", 14)
        for x in (x0 + 0.3, x1 - 0.3):
            for y in (-0.48, 0.48):
                box((x, y, 0.5), (0.11, 0.11, 1.0), "black", 0.02)
    for x in (-2.35, 0.15):
        section((x - 0.08, 0, 1.95), along, [(0, 1.06), (0, 1.20), (0.16, 1.20), (0.16, 1.06)], "paint", 0)
        for y in (-0.85, 0.85):
            box((x, y, 0.6), (0.16, 0.14, 1.25), "paint", 0.02)
    part("drum")  # the sieve turns
    for a in np.arange(30) * math.pi / 15:
        rod(
            (-2.3, 1.0 * math.cos(a), 1.95 + 1.0 * math.sin(a)),
            (0.1, 1.0 * math.cos(a), 1.95 + 1.0 * math.sin(a)),
            0.022,
            "brass",
            8,
        )
    for x in np.linspace(-2.28, 0.08, 9):
        section((x - 0.02, 0, 1.95), along, [(0, 0.985), (0, 1.03), (0.04, 1.03), (0.04, 0.985)], "brass", 0)
    part("bin")
    for y in (-0.95, 0.95):
        box((-1.1, y, 0.36), (2.1, 0.06, 0.66), "red", 0.01)
    for x in (-2.15, -0.05):
        box((x, 0, 0.36), (0.06, 1.94, 0.66), "red", 0.01)
    box((-1.1, 0, 0.05), (2.1, 1.9, 0.06), "red", 0.01)
    part("press")  # joins the rows into a view
    for y in (-0.72, 0.72):
        box((2.6, y, 1.9), (0.5, 0.16, 2.6), "paint", 0.03)
    box((2.6, 0, 3.25), (0.7, 1.7, 0.40), "paint", 0.06)
    for y in (-0.3, 0.3):
        rod((2.6, y, 3.45), (2.6, y, 3.75), 0.14, "steel", 24)
    part("stamp")
    box((2.6, 0, 2.10), (0.62, 0.86, 0.16), "steel", 0.03)
    rod((2.6, 0, 2.15), (2.6, 0, 3.10), 0.10, "steel", 20)
    part("screen")
    box((6.5, 0, 2.55), (0.16, 3.6, 2.2), "black", 0.06)
    box((6.5, 0, 0.75), (0.3, 0.4, 1.5), "cast", 0.04)
    box((6.5, 0, 0.06), (1.0, 1.6, 0.12), "cast", 0.04)


MACHINES = {
    "injector": (injector, {}),
    "exhaust": (exhaust, {}),
    "faults": (lambda: (turbo_open(), cooler_open(), pump_open(), filter_open()), {}),
    "vee": (vee, {"crank": (0, 0, 1.5), "flywheel": (0, 0, 1.5)}),
    "lorry": (lorry, {}),
    "gate": (gate, {}),
    "plant": (plant, {"drum": (0, 0, 1.95)}),
}
