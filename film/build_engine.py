"""Builds the 3D diesel engine for the app and stores it in models3d.npz. Generic inline six, not a copy of any maker's engine.

x runs along the crankshaft and is the way the gas flows through the catalyst, y is up, +z faces the viewer. Run: python film/build_engine.py"""

import math
from pathlib import Path
import numpy as np

PAINT, CHROME, BLACK, RUBBER, DARK, LAMP, REAR, HOT, COPPER, CAST = ((i, 0) if i != 7 else (7, 1) for i in range(10))
FINE = 1  # the film sets 3 for rounder pipes
OUT = Path(__file__).resolve().parents[1] / "src/noxprint/models3d.npz"


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def grid(p, n, m):
    """Points and normals on a grid (rows, columns, 3) -> triangles."""
    a, b, c, d = (np.s_[:-1, :-1], np.s_[1:, :-1], np.s_[1:, 1:], np.s_[:-1, 1:])

    def t(q):
        return np.stack([q[a], q[b], q[c], q[a], q[c], q[d]], 2).reshape(-1, 3)

    out = np.hstack([t(p), t(n)])
    return np.hstack([out, np.tile(np.array(m, float), (len(out), 1))])


def lathe(prof, axis="x", m=CHROME, seg=32, at=(0, 0, 0)):
    seg = seg * FINE if seg > 6 else seg
    out = []
    k = np.linspace(0, 2 * np.pi, seg + 1)
    c, s = np.cos(k), np.sin(k)

    def turn(position, r):
        return np.stack(
            {
                "x": (position + 0 * c, r * c, r * s),
                "y": (r * c, position + 0 * c, r * s),
                "z": (r * c, r * s, position + 0 * c),
            }[axis],
            -1,
        )

    for p, q in zip(prof[:-1], prof[1:]):
        n = unit(np.array([-(q[1] - p[1]), q[0] - p[0]], float))
        nn = turn(n[0], n[1])
        out.append(grid(np.stack([turn(*p), turn(*q)]) + at, np.stack([nn, nn]), m))
    return np.vstack(out)


def tube(path, r, m, seg=14, steps=10):
    """A round pipe along smooth points. r is one radius or one for each point."""
    p = np.array(path, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    rr = np.broadcast_to(r, len(p)).astype(float)
    line, rad = [], []
    seg, steps = max(5, round(seg * 0.72 * FINE)), max(3, round(steps * 0.7 * FINE))
    for i in range(1, len(q) - 2):
        for t in np.linspace(0, 1, steps, endpoint=i == len(q) - 3):
            a, b, c, d = q[i - 1 : i + 3]
            line.append(
                0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3)
            )
            rad.append(rr[i - 1] + (rr[i] - rr[i - 1]) * t)
    line = np.array(line)
    way = unit(np.gradient(line, axis=0))
    u = unit(np.cross(way[0], [0.31, 0.9, 0.2]))
    k = np.linspace(0, 2 * np.pi, seg + 1)
    P, N = [], []
    for o, w, R in zip(line, way, rad):
        u = unit(u - w * (u @ w))
        v = np.cross(w, u)
        n = np.cos(k)[:, None] * u + np.sin(k)[:, None] * v
        P.append(o + n * R)
        N.append(n)
    return grid(np.array(P), np.array(N), m)


def box(x, y, z, w, h, d, m, r=0.03):
    """Box with rounded edges: a cube pushed out from its inner box."""
    r = min(r, w * 0.45, h * 0.45, d * 0.45)
    half = np.array([w, h, d]) / 2
    mid = np.array([x, y, z]) + half
    out = []
    for ax in range(3):
        for sg in (-1, 1):
            i, j = (ax + 1) % 3, (ax + 2) % 3
            small = r < 0.035

            def e(q):
                return (
                    np.r_[-half[q], half[q]]
                    if small
                    else np.r_[-half[q], -half[q] + r * 0.5, -half[q] + r, half[q] - r, half[q] - r * 0.5, half[q]]
                )

            p = np.zeros((2, 2, 3) if small else (6, 6, 3))
            p[..., i], p[..., j] = np.meshgrid(e(i), e(j), indexing="ij")
            p[..., ax] = sg * half[ax]
            core = np.clip(p, -(half - r), half - r)
            n = np.zeros_like(p) if small else unit(p - core)
            if small:
                n[..., ax] = sg  # a thin part does not need a round edge
            out.append(grid(p + mid if small else core + n * r + mid, n, m))
    return np.vstack(out)


def bolt(x, y, z, axis="y", r=0.035, h=0.04, m=CHROME):
    o = {"x": (x, y, z), "y": (x, y, z), "z": (x, y, z)}[axis]
    return lathe([(0, r), (h, r), (h, 0)], axis, m, 6, o)


def moved(a, p=(0, 0, 0), ry=0):
    a = a.copy()
    c, s = math.cos(ry), math.sin(ry)
    R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    a[:, :3] = a[:, :3] @ R.T + p
    a[:, 3:6] = a[:, 3:6] @ R.T
    return a


def volute(x, y, z, big, small, wide, m, way=1):
    """Snail housing: the tube grows around the wheel."""
    k = np.linspace(0, 2 * np.pi, 22)
    grow = small + (wide - small) * k / k[-1]
    R = big + grow * 0.6
    ring = tube(
        np.stack([x + 0 * k, y + R * np.cos(way * k - 1.57), z + R * np.sin(way * k - 1.57)], 1), grow, m, 14, 2
    )
    return np.vstack(
        [
            ring,
            lathe(
                [(-wide * 0.55, 0), (-wide * 0.55, big), (wide * 0.55, big), (wide * 0.55, 0)], "x", m, 30, (x, y, z)
            ),
        ]
    )


CYL = np.linspace(-1.58, 1.58, 6)  # cylinder centres
CRANK_Y, THROW, ROD, BORE = 1.06, 0.20, 0.60, 0.235


def body():
    """Every part of the outside, one list entry for each."""
    P = []
    add = P.append
    # stand
    for z in (-0.78, 0.64):
        add(box(-2.35, 0.05, z, 4.7, 0.07, 0.14, BLACK, 0.012))
        add(box(-2.35, 0.29, z, 4.7, 0.07, 0.14, BLACK, 0.012))
        add(box(-2.35, 0.1, z + 0.05, 4.7, 0.22, 0.04, BLACK, 0.01))
    for x in (-2.2, -0.08, 2.04):
        add(box(x, 0.08, -0.7, 0.16, 0.22, 1.4, BLACK, 0.02))
    for x in (-1.75, 1.75):
        for z in (-0.62, 0.62):
            add(box(x - 0.14, 0.36, z - 0.13, 0.28, 0.10, 0.26, RUBBER, 0.03))
            add(box(x - 0.11, 0.45, z - 0.10, 0.22, 0.42, 0.20, CAST, 0.03))
            add(bolt(x, 0.87, z))
    # oil pan, crankcase, block, head
    add(box(-1.85, 0.42, -0.42, 3.7, 0.42, 0.84, BLACK, 0.10))
    add(box(-1.0, 0.34, -0.36, 1.9, 0.3, 0.72, BLACK, 0.09))
    add(box(-1.98, 0.82, -0.56, 3.96, 0.08, 1.12, CAST, 0.02))
    add(box(-1.95, 0.88, -0.55, 3.9, 0.62, 1.10, PAINT, 0.07))
    add(box(-1.92, 1.42, -0.47, 3.84, 0.78, 0.94, PAINT, 0.06))
    add(box(-1.94, 2.17, -0.50, 3.88, 0.06, 1.0, DARK, 0.015))
    add(box(-1.92, 2.22, -0.48, 3.84, 0.36, 0.96, CAST, 0.04))
    for x in np.linspace(-1.9, 1.9, 7):
        add(box(x - 0.035, 0.95, 0.53, 0.07, 1.15, 0.06, PAINT, 0.02))
        add(box(x - 0.035, 0.95, -0.59, 0.07, 1.15, 0.06, PAINT, 0.02))
    for x in CYL:
        add(lathe([(0, 0.17), (0.05, 0.17), (0.07, 0.13), (0.07, 0)], "z", PAINT, 28, (x, 1.14, 0.545)))
        add(box(x - 0.27, 2.58, -0.36, 0.54, 0.34, 0.72, PAINT, 0.09))
        add(box(x - 0.29, 2.56, -0.39, 0.58, 0.06, 0.78, DARK, 0.015))
        add(box(x - 0.17, 2.90, -0.20, 0.34, 0.035, 0.40, PAINT, 0.015))
        for a in (-0.22, 0.22):
            add(bolt(x + a, 2.62, 0.33, r=0.036, h=0.05))
        add(lathe([(0, 0.05), (0.10, 0.05), (0.10, 0.035), (0.18, 0.035), (0.18, 0)], "y", DARK, 12, (x, 2.90, -0.06)))
        add(
            tube([(x, 3.04, -0.06), (x + 0.02, 3.10, -0.25), (x, 2.8, -0.52), (x, 2.46, -0.62)], 0.017, CHROME, 8, 7)
        )  # fuel pipe
        add(
            tube(
                [(x, 2.42, 0.44), (x, 2.43, 0.62), (x + 0.04, 2.36, 0.78), (x + 0.10, 2.30, 0.84)],
                (0.105, 0.10, 0.10, 0.11),
                HOT,
                14,
                6,
            )
        )
        add(box(x - 0.15, 2.29, 0.47, 0.30, 0.27, 0.05, CAST, 0.02))
    add(tube([(-1.5, 2.46, -0.62), (0, 2.46, -0.62), (1.7, 2.46, -0.62)], 0.05, CHROME, 14, 6))
    add(box(-1.75, 1.75, -0.80, 3.5, 0.34, 0.34, CAST, 0.12))  # fuel rail, air manifold
    # exhaust manifold -> turbo -> over the engine -> catalyst -> sensor -> tailpipe
    add(tube([(1.82, 2.28, 0.86), (0.8, 2.28, 0.86), (-0.2, 2.28, 0.86), (-0.8, 2.28, 0.86)], 0.125, HOT, 18, 8))
    for x in (-0.95, 0.33, 0.97):
        add(lathe([(-0.03, 0.12), (-0.03, 0.155), (0.03, 0.155), (0.03, 0.12)], "x", CHROME, 24, (x, 2.28, 0.86)))
    t = (-1.05, 2.12, 1.22)
    add(tube([(-0.55, 2.28, 0.86), (-0.75, 2.25, 0.98), (-0.98, 2.0, 1.05)], (0.125, 0.12, 0.12), HOT, 16, 8))
    add(volute(t[0] - 0.17, t[1], t[2], 0.17, 0.05, 0.115, HOT))
    add(volute(t[0] + 0.30, t[1], t[2], 0.20, 0.05, 0.13, CAST, -1))
    add(lathe([(-0.12, 0.10), (0.22, 0.10)], "x", CAST, 24, t))
    add(
        lathe(
            [(0.40, 0.13), (0.62, 0.16), (0.64, 0.19), (0.68, 0.19), (0.68, 0.15), (0.46, 0.10), (0.44, 0)],
            "x",
            CHROME,
            32,
            t,
        )
    )
    add(lathe([(0.43, 0.10), (0.50, 0.03), (0.56, 0.025), (0.56, 0)], "x", CHROME, 10, t))
    add(
        tube(
            [
                (-1.30, 2.12, 1.22),
                (-1.65, 2.12, 1.22),
                (-1.98, 2.25, 1.15),
                (-2.12, 2.75, 0.85),
                (-2.12, 3.35, 0.45),
                (-1.95, 3.70, 0.18),
                (-1.60, 3.78, 0.10),
                (-1.25, 3.78, 0.10),
            ],
            0.145,
            HOT,
            20,
            8,
        )
    )
    can = (0, 3.78, 0.10)
    add(lathe([(-1.35, 0.145), (-1.28, 0.16), (-1.05, 0.40), (-1.0, 0.43), (-0.02, 0.43)], "x", CAST, 48, can))
    add(lathe([(-0.02, 0.43), (0.90, 0.43), (0.95, 0.40), (1.18, 0.16), (1.25, 0.13)], "x", CAST, 48, can))
    for x in (-1.0, -0.32, 0.30, 0.90):
        add(lathe([(x - 0.035, 0.42), (x - 0.035, 0.465), (x + 0.035, 0.465), (x + 0.035, 0.42)], "x", CHROME, 48, can))
    for x in (-0.75, 0.62):
        add(box(x - 0.07, 2.95, -0.34, 0.14, 0.52, 0.07, BLACK, 0.015))
        add(box(x - 0.07, 2.95, 0.42, 0.14, 0.52, 0.07, BLACK, 0.015))
        add(box(x - 0.08, 3.28, -0.36, 0.16, 0.10, 0.86, BLACK, 0.02))
    add(
        tube(
            [(1.2, 3.78, 0.10), (1.75, 3.78, 0.10), (2.15, 3.86, 0.10), (2.38, 4.22, 0.10), (2.42, 4.62, 0.10)],
            0.135,
            CHROME,
            20,
            8,
        )
    )
    add(lathe([(-0.03, 0.13), (-0.03, 0.165), (0.03, 0.165), (0.03, 0.13)], "y", CHROME, 28, (2.42, 4.60, 0.10)))
    add(
        lathe(
            [(0, 0.05), (0.12, 0.05), (0.12, 0.075), (0.20, 0.075), (0.20, 0.05), (0.36, 0.05), (0.36, 0)],
            "y",
            (2, 1),
            16,
            (1.55, 3.88, 0.10),
        )
    )
    add(
        tube(
            [(1.55, 4.22, 0.10), (1.5, 4.36, 0), (1.0, 4.32, -0.35), (0.2, 3.6, -0.52), (-0.55, 2.9, -0.60)],
            0.018,
            BLACK,
            8,
            7,
        )
    )
    add(
        lathe([(0, 0.05), (0.10, 0.05), (0.10, 0.07), (0.18, 0.07), (0.18, 0)], "y", BLACK, 14, (-1.48, 3.90, 0.10))
    )  # AdBlue nozzle
    add(tube([(-1.48, 4.08, 0.10), (-1.5, 4.14, 0.0), (-1.9, 3.6, -0.4), (-2.0, 2.4, -0.62)], 0.02, (4, 0), 8, 7))
    # fresh air: compressor to the air manifold on the far side
    add(
        tube(
            [
                (-0.75, 2.46, 1.40),
                (-0.30, 2.72, 1.28),
                (0.6, 2.78, 1.05),
                (1.75, 2.84, 0.72),
                (2.12, 2.72, 0.1),
                (2.05, 2.25, -0.5),
                (1.7, 1.95, -0.64),
            ],
            0.10,
            CAST,
            18,
            8,
        )
    )
    for x, y, z in ((-0.30, 2.72, 1.28),):
        add(lathe([(-0.06, 0.115), (0.06, 0.115)], "x", BLACK, 20, (x, y, z)))
    # bell housing and flywheel side
    add(
        lathe(
            [(-0.30, 0.0), (-0.30, 0.74), (-0.26, 0.80), (-0.05, 0.80), (0, 0.70), (0, 0)],
            "x",
            CAST,
            56,
            (-1.95, 1.25, 0),
        )
    )
    for k in range(12):
        a = k * math.pi / 6
        add(bolt(-2.29, 1.25 + 0.72 * math.cos(a), 0.72 * math.sin(a), "x", 0.045, 0.05))
    add(lathe([(-0.06, 0), (-0.06, 0.56), (0, 0.60), (0.04, 0.60)], "x", DARK, 56, (-2.25, 1.25, 0)))
    # front cover, pumps, generator, filters, control box
    add(box(1.94, 0.90, -0.50, 0.12, 1.45, 1.0, CAST, 0.05))
    add(lathe([(0, 0.20), (0.16, 0.20), (0.18, 0.16), (0.18, 0)], "x", CAST, 30, (2.05, 1.92, 0)))
    add(
        lathe(
            [(-0.28, 0), (-0.28, 0.17), (-0.22, 0.20), (0.12, 0.20), (0.16, 0.16), (0.16, 0)],
            "x",
            CAST,
            32,
            (1.86, 2.02, 0.72),
        )
    )
    for k in range(9):
        add(box(1.62 + k * 0.04, 1.83, 0.70, 0.012, 0.38, 0.22, DARK, 0.004))
    for x in (0.30, 0.66):
        add(
            lathe(
                [(0, 0), (0, 0.11), (0.03, 0.145), (0.52, 0.145), (0.56, 0.12), (0.56, 0)],
                "y",
                (5, 0) if False else BLACK,
                32,
                (x, 0.62, 0.74),
            )
        )
        add(lathe([(0.14, 0.147), (0.30, 0.147)], "y", CAST, 32, (x, 0.62, 0.74)))
        add(box(x - 0.15, 1.18, 0.52, 0.30, 0.14, 0.36, CAST, 0.04))
    add(box(-1.50, 1.34, 0.60, 1.08, 0.56, 0.13, DARK, 0.03))
    add(box(-1.46, 1.38, 0.70, 1.0, 0.48, 0.05, CAST, 0.02))
    for k in range(11):
        add(box(-1.40 + k * 0.085, 1.42, 0.74, 0.03, 0.40, 0.035, CAST, 0.006))
    for k, y in enumerate((1.46, 1.60, 1.74)):
        add(box(-0.42, y, 0.62, 0.13, 0.09, 0.09, BLACK, 0.02))
        add(
            tube(
                [
                    (-0.29, y + 0.045, 0.665),
                    (-0.12, y + 0.05, 0.70),
                    (0.0, 1.75 + k * 0.05, 0.64),
                    (0.3, 1.98 + k * 0.035, 0.56),
                    (1.75, 1.98 + k * 0.035, 0.56),
                ],
                0.016,
                BLACK if k != 1 else (2, 0),
                8,
                7,
            )
        )
    add(tube([(1.2, 1.0, 0.56), (1.3, 1.3, 0.72), (1.25, 2.1, 0.62), (1.2, 2.2, 0.52)], 0.014, COPPER, 8, 7))
    add(tube([(2.02, 1.65, 0.35), (1.75, 1.60, 0.62), (1.2, 1.66, 0.64), (0.3, 1.66, 0.60)], 0.055, CAST, 14, 7))
    add(tube([(-1.05, 2.02, 1.22), (-1.0, 1.75, 1.15), (-0.9, 1.2, 0.8), (-0.86, 0.95, 0.56)], 0.035, CHROME, 12, 7))
    add(lathe([(0, 0.07), (0.08, 0.07), (0.10, 0.09), (0.14, 0.09), (0.14, 0)], "y", DARK, 18, (1.58, 2.93, 0.10)))
    add(tube([(1.0, 2.2, -0.45), (1.0, 2.4, -0.8), (0.2, 1.6, -0.9), (-0.4, 1.2, -0.7)], 0.02, BLACK, 8, 6))
    return P


def pulleys():
    """Turns about x at the crank centre."""
    P = [
        lathe(
            [
                (0, 0),
                (0, 0.29),
                (0.03, 0.31),
                (0.05, 0.27),
                (0.08, 0.31),
                (0.11, 0.27),
                (0.14, 0.31),
                (0.17, 0.29),
                (0.17, 0.12),
                (0.22, 0.11),
                (0.22, 0),
            ],
            "x",
            BLACK,
            44,
        )
    ]
    for k in range(6):
        P.append(bolt(0.16, 0.17 * math.cos(k * 1.047), 0.17 * math.sin(k * 1.047), "x", 0.03, 0.05))
        P.append(
            lathe(
                [(0.172, 0.032), (0.174, 0)],
                "x",
                DARK,
                12,
                (0, 0.235 * math.cos(k * 1.047 + 0.5), 0.235 * math.sin(k * 1.047 + 0.5)),
            )
        )
    return np.vstack(P)


def fan():
    P = [lathe([(0, 0), (0, 0.17), (0.10, 0.17), (0.14, 0.10), (0.14, 0)], "x", CHROME, 28)]
    for k in range(9):
        a = k * 2 * np.pi / 9
        r = np.linspace(0.15, 0.62, 6)
        w = np.linspace(-0.5, 0.5, 4)
        pts = np.zeros((6, 4, 3))
        for i, R in enumerate(r):
            for j, q in enumerate(w):
                t = a + q * (0.42 - 0.10 * i / 5) + 0.10 * i / 5
                pts[i, j] = (0.06 + q * 0.13, R * math.cos(t), R * math.sin(t))
        n = unit(np.cross(np.gradient(pts, axis=0), np.gradient(pts, axis=1)))
        P.append(grid(pts, n, BLACK))
    return np.vstack(P)


def belt():
    """Around the crank pulley, the water pump and the generator."""
    c = [((1.06, 0), 0.29), ((2.02, 0.72), 0.12), ((1.92, 0), 0.17)]
    pts = []
    for (o, r), (p, _), (q, _) in zip(c, c[-1:] + c[:-1], c[1:] + c[:1]):
        mid = np.arctan2(*(np.array(o) - (np.array(p) + np.array(q)) / 2)[::-1])
        pts += [(o[0] + r * math.cos(a), o[1] + r * math.sin(a)) for a in np.linspace(mid - 1.2, mid + 1.2, 9)]
    pts = np.array(pts + pts[:1])
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        n = unit(np.array([b[1] - a[1], -(b[0] - a[0])]))
        P = np.array([[(2.11, *a), (2.20, *a)], [(2.11, *b), (2.20, *b)]])
        N = np.broadcast_to((0, *n), (2, 2, 3))
        out.append(grid(P, N, RUBBER))
    small = [lathe([(2.09, 0), (2.09, r), (2.22, r), (2.22, 0)], "x", CHROME, 30, (0, *o)) for o, r in c[1:]]
    return np.vstack(out + small)


def crank():
    """Turns about x. Throws at 0, 240, 120, 120, 240 and 0 degrees, as in an inline six."""
    P = []
    edge = np.r_[-2.0, (CYL[:-1] + CYL[1:]) / 2, 2.0]
    for a, b in zip(edge - 0.09, edge + 0.09):
        P.append(lathe([(a, 0), (a, 0.105), (b, 0.105), (b, 0)], "x", CHROME, 24))
    for x, deg in zip(CYL, (0, 240, 120, 120, 240, 0)):
        u = np.array([math.cos(math.radians(deg)), math.sin(math.radians(deg))])
        P.append(lathe([(-0.12, 0.085), (0.12, 0.085)], "x", CHROME, 22, (x, *(THROW * u))))
        for s in (-0.17, 0.12):
            v = np.array([-u[1], u[0]])
            shape = [
                u * 0.30 + v * 0.07,
                u * 0.30 - v * 0.07,
                u * 0.05 - v * 0.15,
                -u * 0.12 - v * 0.24,
                -u * 0.30 - v * 0.16,
                -u * 0.30 + v * 0.16,
                -u * 0.12 + v * 0.24,
                u * 0.05 + v * 0.15,
            ]
            for i in range(8):
                a, b = shape[i], shape[(i + 1) % 8]
                n = unit(a + b)
                G = np.array([[(x + s, *a), (x + s + 0.06, *a)], [(x + s, *b), (x + s + 0.06, *b)]])
                P.append(grid(G, np.broadcast_to((0, *n), (2, 2, 3)), CAST))
                for xx, d in ((x + s, -1), (x + s + 0.06, 1)):
                    tri = np.array([(xx, *a), (xx, *b), (xx, 0, 0)])
                    P.append(np.hstack([tri, np.tile([d, 0, 0, *CAST], (3, 1))]))
    return np.vstack(P)


def piston():
    """Pin at 0, 0, 0. The crown carries glow, so it can flash when the cylinder fires."""
    R = BORE * 0.97
    prof = [(-0.13, R * 0.80), (-0.13, R), (0.05, R)]
    for y in (0.06, 0.10, 0.14):
        prof += [(y, R), (y, R * 0.93), (y + 0.018, R * 0.93), (y + 0.018, R)]
    return np.vstack(
        [
            lathe(prof + [(0.20, R)], "y", CHROME, 36),
            lathe([(0.20, R), (0.205, R * 0.72)], "y", (1, 1), 36),
            lathe([(0.205, R * 0.72), (0.15, R * 0.5), (0.18, 0)], "y", (1, 1), 36),
            lathe([(-0.16, 0.05), (0.16, 0.05), (0.16, 0)], "x", CHROME, 16),
        ]
    )


def rod():
    """Small end at 0, big end at -ROD."""
    P = [
        lathe([(-0.06, 0.085), (0.06, 0.085), (0.06, 0.05), (-0.06, 0.05), (-0.06, 0.085)], "x", CAST, 20),
        lathe(
            [(-0.085, 0.135), (0.085, 0.135), (0.085, 0.085), (-0.085, 0.085), (-0.085, 0.135)],
            "x",
            CAST,
            26,
            (0, -ROD, 0),
        ),
        box(-0.022, -ROD + 0.10, -0.05, 0.044, ROD - 0.16, 0.10, CAST, 0.01),
    ]
    for z in (-0.055, 0.055):
        P.append(box(-0.05, -ROD + 0.10, z - 0.012, 0.10, ROD - 0.16, 0.024, CAST, 0.008))
    return np.vstack(P)


def liner():
    """One glass cylinder, from crankcase to head."""
    return lathe([(1.45, BORE), (2.22, BORE)], "y", (0, 0), 30)


def split(v, limit=0.7):
    """Cut long triangles, so the soft shadow has points to sit on."""
    t = v.reshape(-1, 3, 8)
    for _ in range(5):
        e = np.stack([np.linalg.norm(t[:, (i + 1) % 3, :3] - t[:, i, :3], axis=1) for i in range(3)], 1)
        cut = e.max(1) > limit
        if not cut.any():
            break
        s, w = t[cut], e[cut].argmax(1)
        i = np.arange(len(s))
        a, b, c = s[i, w], s[i, (w + 1) % 3], s[i, (w + 2) % 3]
        m = (a + b) / 2
        t = np.concatenate([t[~cut], np.stack([a, m, c], 1), np.stack([m, b, c], 1)])
    t[..., 3:6] = unit(t[..., 3:6])
    return t.reshape(-1, 8)


def shade(v, others=(), cell=0.05):
    """Soft shadow where parts are close together, stored in the fraction of the material number (0 = open, .45 = deep)."""
    t = np.vstack([v, *others]).reshape(-1, 3, 8)[..., :3]
    low = t.min((0, 1)) - 1.5
    full = np.zeros(((t.max((0, 1)) + 1.5 - low) / cell).astype(int) + 2, bool)
    rng = np.random.default_rng(1)
    area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
    k = np.repeat(np.arange(len(t)), np.ceil(area / cell**2 * 3).astype(int) + 1)
    a = rng.random((len(k), 2))
    flip = a.sum(1) > 1
    a[flip] = 1 - a[flip]
    p = t[k, 0] + a[:, :1] * (t[k, 1] - t[k, 0]) + a[:, 1:] * (t[k, 2] - t[k, 0])
    full[tuple(((p - low) / cell).astype(int).T)] = True
    i = np.arange(40) + 0.5
    up = 1 - 2 * i / 40
    ring = np.sqrt(1 - up**2)
    way = np.stack([ring * np.cos(i * 2.39996), up, ring * np.sin(i * 2.39996)], 1)
    blocked, weight = np.zeros(len(v)), np.zeros(len(v))
    for d in way:
        face = np.clip(v[:, 3:6] @ d, 0, 1)
        hit = np.zeros(len(v), bool)
        far = np.zeros(len(v))
        for s in np.arange(0.11, 1.15, 0.07):
            q = v[:, :3] + v[:, 3:6] * 0.05 + d * s
            h = full[tuple(((q - low) / cell).astype(int).T)] & ~hit
            far[h] = 1 - s / 1.3
            hit |= h
        blocked += face * far
        weight += face
    out = v.copy()
    out[:, 6] += np.clip(blocked / np.maximum(weight, 0.01) * 1.15, 0, 1) * 0.45
    return out


if __name__ == "__main__":
    old = dict(np.load(OUT))
    parts = {
        "engine": np.vstack(body()),
        "pulley": pulleys(),
        "fan": fan(),
        "belt": belt(),
        "crank": crank(),
        "piston": piston(),
        "rod": rod(),
        "liner": liner(),
    }
    parts["engine"] = shade(split(parts["engine"]))
    for k in ("truck", "wheel"):
        old.pop(k, None)
    for k, v in parts.items():
        old[k] = np.round(v, 4).astype(np.float32)
        print(k, len(v), "points")
    v = old["engine"]
    n = unit(v[:, 3:6])
    assert np.isfinite(v).all() and np.abs(np.linalg.norm(v[:, 3:6], axis=1) - 1).max() < 0.02, (
        "a surface direction is wrong"
    )
    np.savez_compressed(OUT, **old)
    print(round(OUT.stat().st_size / 1e6, 2), "MB", v[:, :3].min(0), v[:, :3].max(0))
