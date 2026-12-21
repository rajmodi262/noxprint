"""Builds the 3D diesel engine for the app and stores it in models3d.npz. Generic inline six, not a copy of any maker's engine.

x runs along the crankshaft and is the way the gas flows through the catalyst, y is up, +z faces the viewer. Run: python film/build_engine.py"""
import math
from pathlib import Path
import numpy as np

PAINT, CHROME, BLACK, RUBBER, DARK, LAMP, REAR, HOT, COPPER, CAST = ((i, 0) if i != 7 else (7, 1) for i in range(10))
FINE = 1          # the film sets 3 for rounder pipes
OUT = Path(__file__).resolve().parents[1] / "src/noxprint/models3d.npz"
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def grid(p, n, m):
    """Points and normals on a grid (rows, columns, 3) -> triangles."""
    a, b, c, d = (np.s_[:-1, :-1], np.s_[1:, :-1], np.s_[1:, 1:], np.s_[:-1, 1:])
    t = lambda q: np.stack([q[a], q[b], q[c], q[a], q[c], q[d]], 2).reshape(-1, 3)
    out = np.hstack([t(p), t(n)]); return np.hstack([out, np.tile(np.array(m, float), (len(out), 1))])


def lathe(prof, axis="x", m=CHROME, seg=32, at=(0, 0, 0)):
    seg = seg * FINE if seg > 6 else seg; out = []; k = np.linspace(0, 2 * np.pi, seg + 1); c, s = np.cos(k), np.sin(k)
    turn = lambda l, r: np.stack({"x": (l + 0 * c, r * c, r * s), "y": (r * c, l + 0 * c, r * s), "z": (r * c, r * s, l + 0 * c)}[axis], -1)
    for p, q in zip(prof[:-1], prof[1:]):
        n = unit(np.array([-(q[1] - p[1]), q[0] - p[0]], float)); nn = turn(n[0], n[1]); out.append(grid(np.stack([turn(*p), turn(*q)]) + at, np.stack([nn, nn]), m))
    return np.vstack(out)


def tube(path, r, m, seg=14, steps=10):
    """A round pipe along smooth points. r is one radius or one for each point."""
    p = np.array(path, float); q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); rr = np.broadcast_to(r, len(p)).astype(float); line, rad = [], []
    seg, steps = max(5, round(seg * .72 * FINE)), max(3, round(steps * .7 * FINE))
    for i in range(1, len(q) - 2):
        for t in np.linspace(0, 1, steps, endpoint=i == len(q) - 3):
            a, b, c, d = q[i - 1:i + 3]; line.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)); rad.append(rr[i - 1] + (rr[i] - rr[i - 1]) * t)
    line = np.array(line); way = unit(np.gradient(line, axis=0)); u = unit(np.cross(way[0], [.31, .9, .2])); k = np.linspace(0, 2 * np.pi, seg + 1); P, N = [], []
    for o, w, R in zip(line, way, rad):
        u = unit(u - w * (u @ w)); v = np.cross(w, u); n = np.cos(k)[:, None] * u + np.sin(k)[:, None] * v; P.append(o + n * R); N.append(n)
    return grid(np.array(P), np.array(N), m)


def box(x, y, z, w, h, d, m, r=.03):
    """Box with rounded edges: a cube pushed out from its inner box."""
    r = min(r, w * .45, h * .45, d * .45); half = np.array([w, h, d]) / 2; mid = np.array([x, y, z]) + half; out = []
    for ax in range(3):
        for sg in (-1, 1):
            i, j = (ax + 1) % 3, (ax + 2) % 3; small = r < .035; e = lambda q: np.r_[-half[q], half[q]] if small else np.r_[-half[q], -half[q] + r * .5, -half[q] + r, half[q] - r, half[q] - r * .5, half[q]]
            p = np.zeros((2, 2, 3) if small else (6, 6, 3)); p[..., i], p[..., j] = np.meshgrid(e(i), e(j), indexing="ij"); p[..., ax] = sg * half[ax]
            core = np.clip(p, -(half - r), half - r); n = np.zeros_like(p) if small else unit(p - core)
            if small: n[..., ax] = sg                          # a thin part does not need a round edge
            out.append(grid(p + mid if small else core + n * r + mid, n, m))
    return np.vstack(out)


def bolt(x, y, z, axis="y", r=.035, h=.04, m=CHROME):
    o = {"x": (x, y, z), "y": (x, y, z), "z": (x, y, z)}[axis]; return lathe([(0, r), (h, r), (h, 0)], axis, m, 6, o)


def moved(a, p=(0, 0, 0), ry=0):
    a = a.copy(); c, s = math.cos(ry), math.sin(ry); R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]); a[:, :3] = a[:, :3] @ R.T + p; a[:, 3:6] = a[:, 3:6] @ R.T; return a


def volute(x, y, z, big, small, wide, m, way=1):
    """Snail housing: the tube grows around the wheel."""
    k = np.linspace(0, 2 * np.pi, 22); grow = small + (wide - small) * k / k[-1]; R = big + grow * .6
    ring = tube(np.stack([x + 0 * k, y + R * np.cos(way * k - 1.57), z + R * np.sin(way * k - 1.57)], 1), grow, m, 14, 2)
    return np.vstack([ring, lathe([(-wide * .55, 0), (-wide * .55, big), (wide * .55, big), (wide * .55, 0)], "x", m, 30, (x, y, z))])


CYL = np.linspace(-1.58, 1.58, 6)          # cylinder centres
CRANK_Y, THROW, ROD, BORE = 1.06, .20, .60, .235


def body():
    """Every part of the outside, one list entry for each."""
    P = []; add = P.append
    # stand
    for z in (-.78, .64): add(box(-2.35, .05, z, 4.7, .07, .14, BLACK, .012)); add(box(-2.35, .29, z, 4.7, .07, .14, BLACK, .012)); add(box(-2.35, .1, z + .05, 4.7, .22, .04, BLACK, .01))
    for x in (-2.2, -.08, 2.04): add(box(x, .08, -.7, .16, .22, 1.4, BLACK, .02))
    for x in (-1.75, 1.75):
        for z in (-.62, .62): add(box(x - .14, .36, z - .13, .28, .10, .26, RUBBER, .03)); add(box(x - .11, .45, z - .10, .22, .42, .20, CAST, .03)); add(bolt(x, .87, z))
    # oil pan, crankcase, block, head
    add(box(-1.85, .42, -.42, 3.7, .42, .84, BLACK, .10)); add(box(-1.0, .34, -.36, 1.9, .3, .72, BLACK, .09)); add(box(-1.98, .82, -.56, 3.96, .08, 1.12, CAST, .02))
    add(box(-1.95, .88, -.55, 3.9, .62, 1.10, PAINT, .07)); add(box(-1.92, 1.42, -.47, 3.84, .78, .94, PAINT, .06)); add(box(-1.94, 2.17, -.50, 3.88, .06, 1.0, DARK, .015)); add(box(-1.92, 2.22, -.48, 3.84, .36, .96, CAST, .04))
    for x in np.linspace(-1.9, 1.9, 7):
        add(box(x - .035, .95, .53, .07, 1.15, .06, PAINT, .02)); add(box(x - .035, .95, -.59, .07, 1.15, .06, PAINT, .02))
    for x in CYL:
        add(lathe([(0, .17), (.05, .17), (.07, .13), (.07, 0)], "z", PAINT, 28, (x, 1.14, .545)));
        add(box(x - .27, 2.58, -.36, .54, .34, .72, PAINT, .09)); add(box(x - .29, 2.56, -.39, .58, .06, .78, DARK, .015)); add(box(x - .17, 2.90, -.20, .34, .035, .40, PAINT, .015))
        for a in (-.22, .22):
            add(bolt(x + a, 2.62, .33, r=.036, h=.05))
        add(lathe([(0, .05), (.10, .05), (.10, .035), (.18, .035), (.18, 0)], "y", DARK, 12, (x, 2.90, -.06)))
        add(tube([(x, 3.04, -.06), (x + .02, 3.10, -.25), (x, 2.8, -.52), (x, 2.46, -.62)], .017, CHROME, 8, 7))                                   # fuel pipe
        add(tube([(x, 2.42, .44), (x, 2.43, .62), (x + .04, 2.36, .78), (x + .10, 2.30, .84)], (.105, .10, .10, .11), HOT, 14, 6)); add(box(x - .15, 2.29, .47, .30, .27, .05, CAST, .02))
    add(tube([(-1.5, 2.46, -.62), (0, 2.46, -.62), (1.7, 2.46, -.62)], .05, CHROME, 14, 6)); add(box(-1.75, 1.75, -.80, 3.5, .34, .34, CAST, .12))     # fuel rail, air manifold
    # exhaust manifold -> turbo -> over the engine -> catalyst -> sensor -> tailpipe
    add(tube([(1.82, 2.28, .86), (.8, 2.28, .86), (-.2, 2.28, .86), (-.8, 2.28, .86)], .125, HOT, 18, 8))
    for x in (-.95, .33, .97): add(lathe([(-.03, .12), (-.03, .155), (.03, .155), (.03, .12)], "x", CHROME, 24, (x, 2.28, .86)))
    t = (-1.05, 2.12, 1.22); add(tube([(-.55, 2.28, .86), (-.75, 2.25, .98), (-.98, 2.0, 1.05)], (.125, .12, .12), HOT, 16, 8)); add(volute(t[0] - .17, t[1], t[2], .17, .05, .115, HOT)); add(volute(t[0] + .30, t[1], t[2], .20, .05, .13, CAST, -1))
    add(lathe([(-.12, .10), (.22, .10)], "x", CAST, 24, t)); add(lathe([(.40, .13), (.62, .16), (.64, .19), (.68, .19), (.68, .15), (.46, .10), (.44, 0)], "x", CHROME, 32, t)); add(lathe([(.43, .10), (.50, .03), (.56, .025), (.56, 0)], "x", CHROME, 10, t))
    add(tube([(-1.30, 2.12, 1.22), (-1.65, 2.12, 1.22), (-1.98, 2.25, 1.15), (-2.12, 2.75, .85), (-2.12, 3.35, .45), (-1.95, 3.70, .18), (-1.60, 3.78, .10), (-1.25, 3.78, .10)], .145, HOT, 20, 8))
    can = (0, 3.78, .10)
    add(lathe([(-1.35, .145), (-1.28, .16), (-1.05, .40), (-1.0, .43), (-.02, .43)], "x", CAST, 48, can)); add(lathe([(-.02, .43), (.90, .43), (.95, .40), (1.18, .16), (1.25, .13)], "x", CAST, 48, can))
    for x in (-1.0, -.32, .30, .90): add(lathe([(x - .035, .42), (x - .035, .465), (x + .035, .465), (x + .035, .42)], "x", CHROME, 48, can))
    for x in (-.75, .62): add(box(x - .07, 2.95, -.34, .14, .52, .07, BLACK, .015)); add(box(x - .07, 2.95, .42, .14, .52, .07, BLACK, .015)); add(box(x - .08, 3.28, -.36, .16, .10, .86, BLACK, .02))
    add(tube([(1.2, 3.78, .10), (1.75, 3.78, .10), (2.15, 3.86, .10), (2.38, 4.22, .10), (2.42, 4.62, .10)], .135, CHROME, 20, 8)); add(lathe([(-.03, .13), (-.03, .165), (.03, .165), (.03, .13)], "y", CHROME, 28, (2.42, 4.60, .10)))
    add(lathe([(0, .05), (.12, .05), (.12, .075), (.20, .075), (.20, .05), (.36, .05), (.36, 0)], "y", (2, 1), 16, (1.55, 3.88, .10))); add(tube([(1.55, 4.22, .10), (1.5, 4.36, 0), (1.0, 4.32, -.35), (.2, 3.6, -.52), (-.55, 2.9, -.60)], .018, BLACK, 8, 7))
    add(lathe([(0, .05), (.10, .05), (.10, .07), (.18, .07), (.18, 0)], "y", BLACK, 14, (-1.48, 3.90, .10)))                                                                  # AdBlue nozzle
    add(tube([(-1.48, 4.08, .10), (-1.5, 4.14, .0), (-1.9, 3.6, -.4), (-2.0, 2.4, -.62)], .02, (4, 0), 8, 7))
    # fresh air: compressor to the air manifold on the far side
    add(tube([(-.75, 2.46, 1.40), (-.30, 2.72, 1.28), (.6, 2.78, 1.05), (1.75, 2.84, .72), (2.12, 2.72, .1), (2.05, 2.25, -.5), (1.7, 1.95, -.64)], .10, CAST, 18, 8))
    for x, y, z in ((-.30, 2.72, 1.28),): add(lathe([(-.06, .115), (.06, .115)], "x", BLACK, 20, (x, y, z)))
    # bell housing and flywheel side
    add(lathe([(-.30, .0), (-.30, .74), (-.26, .80), (-.05, .80), (0, .70), (0, 0)], "x", CAST, 56, (-1.95, 1.25, 0)))
    for k in range(12): a = k * math.pi / 6; add(bolt(-2.29, 1.25 + .72 * math.cos(a), .72 * math.sin(a), "x", .045, .05))
    add(lathe([(-.06, 0), (-.06, .56), (0, .60), (.04, .60)], "x", DARK, 56, (-2.25, 1.25, 0)))
    # front cover, pumps, generator, filters, control box
    add(box(1.94, .90, -.50, .12, 1.45, 1.0, CAST, .05)); add(lathe([(0, .20), (.16, .20), (.18, .16), (.18, 0)], "x", CAST, 30, (2.05, 1.92, 0))); add(lathe([(-.28, 0), (-.28, .17), (-.22, .20), (.12, .20), (.16, .16), (.16, 0)], "x", CAST, 32, (1.86, 2.02, .72)))
    for k in range(9): add(box(1.62 + k * .04, 1.83, .70, .012, .38, .22, DARK, .004))
    for x in (.30, .66): add(lathe([(0, 0), (0, .11), (.03, .145), (.52, .145), (.56, .12), (.56, 0)], "y", (5, 0) if False else BLACK, 32, (x, .62, .74))); add(lathe([(.14, .147), (.30, .147)], "y", CAST, 32, (x, .62, .74))); add(box(x - .15, 1.18, .52, .30, .14, .36, CAST, .04))
    add(box(-1.50, 1.34, .60, 1.08, .56, .13, DARK, .03)); add(box(-1.46, 1.38, .70, 1.0, .48, .05, CAST, .02))
    for k in range(11): add(box(-1.40 + k * .085, 1.42, .74, .03, .40, .035, CAST, .006))
    for k, y in enumerate((1.46, 1.60, 1.74)): add(box(-.42, y, .62, .13, .09, .09, BLACK, .02)); add(tube([(-.29, y + .045, .665), (-.12, y + .05, .70), (.0, 1.75 + k * .05, .64), (.3, 1.98 + k * .035, .56), (1.75, 1.98 + k * .035, .56)], .016, BLACK if k != 1 else (2, 0), 8, 7))
    add(tube([(1.2, 1.0, .56), (1.3, 1.3, .72), (1.25, 2.1, .62), (1.2, 2.2, .52)], .014, COPPER, 8, 7)); add(tube([(2.02, 1.65, .35), (1.75, 1.60, .62), (1.2, 1.66, .64), (.3, 1.66, .60)], .055, CAST, 14, 7))
    add(tube([(-1.05, 2.02, 1.22), (-1.0, 1.75, 1.15), (-.9, 1.2, .8), (-.86, .95, .56)], .035, CHROME, 12, 7)); add(lathe([(0, .07), (.08, .07), (.10, .09), (.14, .09), (.14, 0)], "y", DARK, 18, (1.58, 2.93, .10)))
    add(tube([(1.0, 2.2, -.45), (1.0, 2.4, -.8), (.2, 1.6, -.9), (-.4, 1.2, -.7)], .02, BLACK, 8, 6))
    return P


def pulleys():
    """Turns about x at the crank centre."""
    P = [lathe([(0, 0), (0, .29), (.03, .31), (.05, .27), (.08, .31), (.11, .27), (.14, .31), (.17, .29), (.17, .12), (.22, .11), (.22, 0)], "x", BLACK, 44)]
    for k in range(6): P.append(bolt(.16, .17 * math.cos(k * 1.047), .17 * math.sin(k * 1.047), "x", .03, .05)); P.append(lathe([(.172, .032), (.174, 0)], "x", DARK, 12, (0, .235 * math.cos(k * 1.047 + .5), .235 * math.sin(k * 1.047 + .5))))
    return np.vstack(P)


def fan():
    P = [lathe([(0, 0), (0, .17), (.10, .17), (.14, .10), (.14, 0)], "x", CHROME, 28)]
    for k in range(9):
        a = k * 2 * np.pi / 9; r = np.linspace(.15, .62, 6); w = np.linspace(-.5, .5, 4); pts = np.zeros((6, 4, 3))
        for i, R in enumerate(r):
            for j, q in enumerate(w): t = a + q * (.42 - .10 * i / 5) + .10 * i / 5; pts[i, j] = (.06 + q * .13, R * math.cos(t), R * math.sin(t))
        n = unit(np.cross(np.gradient(pts, axis=0), np.gradient(pts, axis=1))); P.append(grid(pts, n, BLACK))
    return np.vstack(P)


def belt():
    """Around the crank pulley, the water pump and the generator."""
    c = [((1.06, 0), .29), ((2.02, .72), .12), ((1.92, 0), .17)]; pts = []
    for (o, r), (p, _), (q, _) in zip(c, c[-1:] + c[:-1], c[1:] + c[:1]):
        mid = np.arctan2(*(np.array(o) - (np.array(p) + np.array(q)) / 2)[::-1]); pts += [(o[0] + r * math.cos(a), o[1] + r * math.sin(a)) for a in np.linspace(mid - 1.2, mid + 1.2, 9)]
    pts = np.array(pts + pts[:1]); out = []
    for a, b in zip(pts[:-1], pts[1:]):
        n = unit(np.array([b[1] - a[1], -(b[0] - a[0])])); P = np.array([[(2.11, *a), (2.20, *a)], [(2.11, *b), (2.20, *b)]]); N = np.broadcast_to((0, *n), (2, 2, 3)); out.append(grid(P, N, RUBBER))
    small = [lathe([(2.09, 0), (2.09, r), (2.22, r), (2.22, 0)], "x", CHROME, 30, (0, *o)) for o, r in c[1:]]
    return np.vstack(out + small)


def crank():
    """Turns about x. Throws at 0, 240, 120, 120, 240 and 0 degrees, as in an inline six."""
    P = []; edge = np.r_[-2.0, (CYL[:-1] + CYL[1:]) / 2, 2.0]
    for a, b in zip(edge - .09, edge + .09): P.append(lathe([(a, 0), (a, .105), (b, .105), (b, 0)], "x", CHROME, 24))
    for x, deg in zip(CYL, (0, 240, 120, 120, 240, 0)):
        u = np.array([math.cos(math.radians(deg)), math.sin(math.radians(deg))]); P.append(lathe([(-.12, .085), (.12, .085)], "x", CHROME, 22, (x, *(THROW * u))))
        for s in (-.17, .12):
            v = np.array([-u[1], u[0]]); shape = [u * .30 + v * .07, u * .30 - v * .07, u * .05 - v * .15, -u * .12 - v * .24, -u * .30 - v * .16, -u * .30 + v * .16, -u * .12 + v * .24, u * .05 + v * .15]
            for i in range(8):
                a, b = shape[i], shape[(i + 1) % 8]; n = unit(a + b); G = np.array([[(x + s, *a), (x + s + .06, *a)], [(x + s, *b), (x + s + .06, *b)]]); P.append(grid(G, np.broadcast_to((0, *n), (2, 2, 3)), CAST))
                for xx, d in ((x + s, -1), (x + s + .06, 1)): tri = np.array([(xx, *a), (xx, *b), (xx, 0, 0)]); P.append(np.hstack([tri, np.tile([d, 0, 0, *CAST], (3, 1))]))
    return np.vstack(P)


def piston():
    """Pin at 0, 0, 0. The crown carries glow, so it can flash when the cylinder fires."""
    R = BORE * .97; prof = [(-.13, R * .80), (-.13, R), (.05, R)]
    for y in (.06, .10, .14): prof += [(y, R), (y, R * .93), (y + .018, R * .93), (y + .018, R)]
    return np.vstack([lathe(prof + [(.20, R)], "y", CHROME, 36), lathe([(.20, R), (.205, R * .72)], "y", (1, 1), 36), lathe([(.205, R * .72), (.15, R * .5), (.18, 0)], "y", (1, 1), 36), lathe([(-.16, .05), (.16, .05), (.16, 0)], "x", CHROME, 16)])


def rod():
    """Small end at 0, big end at -ROD."""
    P = [lathe([(-.06, .085), (.06, .085), (.06, .05), (-.06, .05), (-.06, .085)], "x", CAST, 20), lathe([(-.085, .135), (.085, .135), (.085, .085), (-.085, .085), (-.085, .135)], "x", CAST, 26, (0, -ROD, 0)), box(-.022, -ROD + .10, -.05, .044, ROD - .16, .10, CAST, .01)]
    for z in (-.055, .055): P.append(box(-.05, -ROD + .10, z - .012, .10, ROD - .16, .024, CAST, .008))
    return np.vstack(P)


def liner():
    """One glass cylinder, from crankcase to head."""
    return lathe([(1.45, BORE), (2.22, BORE)], "y", (0, 0), 30)


def split(v, limit=.7):
    """Cut long triangles, so the soft shadow has points to sit on."""
    t = v.reshape(-1, 3, 8)
    for _ in range(5):
        e = np.stack([np.linalg.norm(t[:, (i + 1) % 3, :3] - t[:, i, :3], axis=1) for i in range(3)], 1); cut = e.max(1) > limit
        if not cut.any(): break
        s, w = t[cut], e[cut].argmax(1); i = np.arange(len(s)); a, b, c = s[i, w], s[i, (w + 1) % 3], s[i, (w + 2) % 3]; m = (a + b) / 2
        t = np.concatenate([t[~cut], np.stack([a, m, c], 1), np.stack([m, b, c], 1)])
    t[..., 3:6] = unit(t[..., 3:6]); return t.reshape(-1, 8)


def shade(v, others=(), cell=.05):
    """Soft shadow where parts are close together, stored in the fraction of the material number (0 = open, .45 = deep)."""
    t = np.vstack([v, *others]).reshape(-1, 3, 8)[..., :3]; low = t.min((0, 1)) - 1.5; full = np.zeros(((t.max((0, 1)) + 1.5 - low) / cell).astype(int) + 2, bool); rng = np.random.default_rng(1)
    area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2; k = np.repeat(np.arange(len(t)), np.ceil(area / cell ** 2 * 3).astype(int) + 1); a = rng.random((len(k), 2)); flip = a.sum(1) > 1; a[flip] = 1 - a[flip]
    p = t[k, 0] + a[:, :1] * (t[k, 1] - t[k, 0]) + a[:, 1:] * (t[k, 2] - t[k, 0]); full[tuple(((p - low) / cell).astype(int).T)] = True
    i = np.arange(40) + .5; up = 1 - 2 * i / 40; ring = np.sqrt(1 - up ** 2); way = np.stack([ring * np.cos(i * 2.39996), up, ring * np.sin(i * 2.39996)], 1); blocked, weight = np.zeros(len(v)), np.zeros(len(v))
    for d in way:
        face = np.clip(v[:, 3:6] @ d, 0, 1); hit = np.zeros(len(v), bool); far = np.zeros(len(v))
        for s in np.arange(.11, 1.15, .07):
            q = v[:, :3] + v[:, 3:6] * .05 + d * s; h = full[tuple(((q - low) / cell).astype(int).T)] & ~hit; far[h] = 1 - s / 1.3; hit |= h
        blocked += face * far; weight += face
    out = v.copy(); out[:, 6] += np.clip(blocked / np.maximum(weight, .01) * 1.15, 0, 1) * .45; return out


if __name__ == "__main__":
    old = dict(np.load(OUT)); parts = {"engine": np.vstack(body()), "pulley": pulleys(), "fan": fan(), "belt": belt(), "crank": crank(), "piston": piston(), "rod": rod(), "liner": liner()}
    parts["engine"] = shade(split(parts["engine"]))
    for k in ("truck", "wheel"): old.pop(k, None)
    for k, v in parts.items(): old[k] = np.round(v, 4).astype(np.float32); print(k, len(v), "points")
    v = old["engine"]; n = unit(v[:, 3:6]); assert np.isfinite(v).all() and np.abs(np.linalg.norm(v[:, 3:6], axis=1) - 1).max() < .02, "a surface direction is wrong"
    np.savez_compressed(OUT, **old); print(round(OUT.stat().st_size / 1e6, 2), "MB", v[:, :3].min(0), v[:, :3].max(0))
