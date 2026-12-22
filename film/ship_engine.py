"""The ship engine room, modelled part by part in Blender. A generic medium-speed marine diesel: the maker of the Gloria's engine is not known, so this is an illustration.
Every part that the ship's records measure has its own model.

Run from the project folder:
  blender -b --factory-startup -P film/ship_engine.py -- mesh                        writes src/noxprint/ship3d.npz for the app
  blender -b --factory-startup -P film/ship_engine.py -- <folder> <percent> [names]  draws the pictures for Power BI

Here x runs along the crankshaft, z is up and the viewer stands at negative y."""

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
S = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

CYL = [-1.85 + 0.74 * i for i in range(6)]
CRANK_Z, THROW, ROD = 1.22, 0.25, 0.86  # src/noxprint/ship.py moves the pistons with the same sizes
ANGLE = [math.radians(a) for a in (0, 240, 120, 120, 240, 0)]
# material number of the app's shader, then colour, metal, roughness and coat for the pictures
MATS = {
    "paint": (0, (0.13, 0.33, 0.30), 0, 0.32, 0.8),
    "steel": (1, (0.72, 0.74, 0.76), 1, 0.16, 0),
    "black": (2, (0.02, 0.024, 0.028), 0.3, 0.42, 0.2),
    "rubber": (3, (0.012, 0.012, 0.013), 0, 0.75, 0),
    "glass": (4, (0.02, 0.05, 0.06), 0, 0.05, 1),
    "lamp": (5, (1, 0.9, 0.7), 0, 0.4, 0),
    "red": (6, (0.6, 0.02, 0.01), 0, 0.3, 0.6),
    "hot": (7, (0.42, 0.16, 0.07), 1, 0.34, 0),
    "brass": (8, (0.83, 0.50, 0.18), 1, 0.24, 0),
    "cast": (9, (0.26, 0.30, 0.31), 0.75, 0.46, 0),
}
M, PARTS, NOW = {}, {}, [None]


def material(name, colour, metal, rough, coat):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, links = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    for k, v in {
        "Base Color": (*colour, 1),
        "Metallic": metal,
        "Roughness": rough,
        "Coat Weight": coat,
        "Coat Roughness": 0.08,
    }.items():
        b.inputs[k].default_value = v
    if name == "lamp":
        b.inputs["Emission Color"].default_value = (1, 0.78, 0.45, 1)
        b.inputs["Emission Strength"].default_value = 5
    if name in ("cast", "black", "paint", "hot"):  # sand-cast surfaces are never perfectly smooth
        t = n.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = 45
        t.inputs["Detail"].default_value = 8
        u = n.new("ShaderNodeBump")
        u.inputs["Strength"].default_value = 0.10 if name == "paint" else 0.28
        u.inputs["Distance"].default_value = 0.012
        links.new(t.outputs["Fac"], u.inputs["Height"])
        links.new(u.outputs["Normal"], b.inputs["Normal"])
    return m


for k, (_, *v) in MATS.items():
    M[k] = material(k, *v)


# ---------- shapes
def part(name):
    NOW[0] = PARTS.setdefault(name, [])


def solid(verts, faces, mat, bevel=0.0, steps=2):
    me = bpy.data.meshes.new("m")
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.materials.append(M[mat])
    o = bpy.data.objects.new("shape", me)
    S.collection.objects.link(o)
    if bevel:
        b = o.modifiers.new("edge", "BEVEL")
        b.width, b.segments, b.limit_method, b.angle_limit = bevel, steps, "ANGLE", math.radians(40)
    NOW[0].append(o)


def frame(axis):
    """Turns z into the given direction."""
    return Vector(axis).normalized().to_track_quat("Z", "Y").to_matrix()


def box(at, size, mat, bevel=0.03, steps=2, turn=(0, 0, 0)):
    corners = [(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    r = Matrix.Rotation(turn[2], 3, "Z") @ Matrix.Rotation(turn[1], 3, "Y") @ Matrix.Rotation(turn[0], 3, "X")
    solid(
        [r @ Vector((a * size[0], b * size[1], c * size[2])) + Vector(at) for a, b, c in corners],
        faces,
        mat,
        min(bevel, min(size) * 0.45),
        steps,
    )


def tube_faces(rows, seg):
    f = [
        (i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j)
        for i in range(rows - 1)
        for j in range(seg)
    ]
    return f + [tuple(range(seg))[::-1], tuple((rows - 1) * seg + j for j in range(seg))]


def lathe(at, axis, profile, mat, seg=32, bevel=0.0):
    """(distance along the axis, radius) pairs turned round the axis."""
    q = frame(axis)
    v = [
        q @ Vector((r * math.cos(a), r * math.sin(a), h)) + Vector(at)
        for h, r in profile
        for a in np.arange(seg) * 2 * math.pi / seg
    ]
    solid(v, tube_faces(len(profile), seg), mat, bevel)


def rod(a, b, r, mat, seg=20):
    a, b = Vector(a), Vector(b)
    lathe(a, b - a, [(0, r), ((b - a).length, r)], mat, seg)


def pipe(points, r, mat, seg=14, steps=8, flange=""):
    """A smooth pipe through the points. r is one radius or one for each point."""
    p = np.array(points, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    rr = np.broadcast_to(r, len(p)).astype(float)
    line, rad = [], []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1 : i + 3]
        for t in np.linspace(0, 1, steps, endpoint=i == len(q) - 3):
            line.append(
                0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3)
            )
            rad.append(rr[i - 1] + (rr[i] - rr[i - 1]) * t)
    line = np.array(line)
    way = np.gradient(line, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    u, v = np.cross(way[0], (0.31, 0.9, 0.2)), []
    for o, w, size in zip(line, way, rad):
        u = u - w * (u @ w)
        u /= np.linalg.norm(u)
        s = np.cross(w, u)
        v += [o + size * (math.cos(a) * u + math.sin(a) * s) for a in np.arange(seg) * 2 * math.pi / seg]
    solid(v, tube_faces(len(line), seg), mat)
    if flange:
        ring(line[0], way[0], rad[0] * 1.55, 0.05, flange)
        ring(line[-1], -way[-1], rad[-1] * 1.55, 0.05, flange)


def bolts(at, axis, r, n, size=0.022, mat="steel"):
    q = frame(axis)
    for a in np.arange(n) * 2 * math.pi / n:
        lathe(
            Vector(at) + q @ Vector((r * math.cos(a), r * math.sin(a), 0)),
            axis,
            [(0, size), (size * 1.3, size), (size * 1.5, size * 0.6)],
            mat,
            6,
        )


def ring(at, axis, r, deep, mat="cast", n=8):
    lathe(at, axis, [(0, r), (deep, r)], mat, 28, 0.006)
    bolts(Vector(at) + Vector(axis).normalized() * deep, axis, r * 0.82, n, max(0.010, r * 0.09))


def gauge(at, way=(0, -1, 0), r=0.075):
    w, q = Vector(way).normalized(), frame(way)
    lathe(at, way, [(0, r), (0.05, r), (0.055, r * 0.86)], "brass", 24)
    lathe(Vector(at) + w * 0.05, way, [(0, r * 0.84), (0.008, r * 0.84)], "lamp", 24)
    box(
        Vector(at) + w * 0.064 + q @ Vector((r * 0.18, r * 0.18, 0)),
        (r * 0.9, 0.006, 0.012),
        "black",
        0,
        1,
        (0, -0.8, 0),
    )


# ---------- the main engine
def frame_and_block():
    part("bed")
    for y in (-0.78, 0.78):
        box((0.9, y, 0.10), (9.2, 0.34, 0.10), "cast", 0.015)
        box((0.9, y, 0.24), (9.2, 0.07, 0.22), "cast", 0.01)
        box((0.9, y, 0.36), (9.2, 0.30, 0.06), "cast", 0.015)
        for x in np.arange(-3.4, 5.4, 0.62):
            box((x, y, 0.24), (0.04, 0.28, 0.2), "cast", 0.008)
            rod((x + 0.31, y, 0.39), (x + 0.31, y, 0.43), 0.035, "steel", 6)
    for x in (-3.2, -1.2, 1.2, 3.3, 5.2):
        box((x, 0, 0.16), (0.16, 1.6, 0.16), "cast", 0.02)
    part("sump")
    box((0, 0, 0.60), (4.62, 1.16, 0.44), "cast", 0.10, 3)
    pipe([(1.9, -0.6, 0.55), (1.9, -0.8, 0.55), (1.9, -0.9, 0.7)], 0.04, "brass")
    rod((1.9, -0.9, 0.68), (1.9, -0.9, 0.78), 0.06, "red")
    for x in np.arange(-2.1, 2.2, 0.35):
        for y in (-0.6, 0.6):
            rod((x, y, 0.80), (x, y, 0.87), 0.025, "steel", 6)
    part("block")
    box((0, 0, 1.42), (4.70, 1.24, 1.16), "paint", 0.07, 3)
    box((0, 0, 0.85), (4.80, 1.40, 0.10), "paint", 0.03)
    box((0, 0, 2.02), (4.76, 1.34, 0.09), "paint", 0.03)
    box((0, 0.02, 2.32), (4.62, 0.86, 0.56), "paint", 0.05)
    for x in [CYL[0] - 0.37 + 0.74 * i for i in range(7)]:
        for s in (-1, 1):
            box((x, s * 0.635, 1.42), (0.07, 0.06, 1.1), "paint", 0.02)
            box((x, 0.02 + s * 0.45, 2.32), (0.06, 0.06, 0.5), "paint", 0.02)
    box((-2.46, 0, 1.45), (0.24, 1.16, 1.24), "cast", 0.08, 3)
    bolts((-2.585, 0, 1.45), (-1, 0, 0), 0.5, 14)


def cylinder(i, x):
    part("doors")
    for s in (-1, 1):
        lathe(
            (x, s * 0.62, 1.36),
            (0, s, 0),
            [(0, 0.285), (0.05, 0.285), (0.075, 0.255), (0.085, 0.16), (0.10, 0.15)],
            "cast",
            32,
        )
        bolts((x, s * 0.675, 1.36), (0, s, 0), 0.262, 10, 0.020)
        rod((x - 0.09, s * 0.74, 1.36), (x + 0.09, s * 0.74, 1.36), 0.016, "steel", 10)
        for q in (-0.09, 0.09):
            rod((x + q, s * 0.69, 1.36), (x + q, s * 0.74, 1.36), 0.014, "steel", 8)
    part(f"head{i + 1}")
    box((x, 0, 2.66), (0.66, 0.92, 0.12), "cast", 0.02)
    box((x, 0, 2.90), (0.60, 0.84, 0.38), "paint", 0.06, 3)
    box((x, 0, 3.12), (0.56, 0.78, 0.06), "cast", 0.015)
    box((x, 0, 3.28), (0.50, 0.70, 0.28), "cast", 0.10, 4)
    for a in (-0.26, 0.26):
        for b in (-0.38, 0.38):
            rod((x + a, b, 2.72), (x + a, b, 2.86), 0.042, "steel", 6)
            rod((x + a, b, 2.84), (x + a, b, 2.92), 0.022, "steel", 8)
    lathe((x, 0, 3.42), (0, 0, 1), [(0, 0.075), (0.03, 0.075), (0.05, 0.045), (0.14, 0.045), (0.15, 0.02)], "steel", 16)
    rod((x - 0.13, 0, 3.49), (x + 0.13, 0, 3.49), 0.014, "brass", 8)
    pipe(
        [(x - 0.18, -0.42, 2.86), (x - 0.18, -0.56, 2.86), (x - 0.18, -0.62, 2.96)], 0.022, "brass", 10
    )  # indicator valve
    lathe((x - 0.18, -0.62, 2.95), (0, 0, 1), [(0, 0.03), (0.06, 0.03), (0.07, 0.05), (0.09, 0.05)], "red", 10)
    lathe(
        (x + 0.15, 0.43, 3.02), (0, 1, 0), [(0, 0.13), (0.04, 0.13), (0.05, 0.10), (0.10, 0.10)], "cast", 24
    )  # exhaust port
    part("sensors")  # one exhaust thermometer for each cylinder
    rod((x + 0.15, 0.72, 3.22), (x + 0.15, 0.50, 3.52), 0.020, "steel", 10)
    lathe((x + 0.15, 0.50, 3.52), (0, -0.6, 0.8), [(0, 0.05), (0.09, 0.05), (0.10, 0.03)], "brass", 12)
    pipe(
        [(x + 0.15, 0.46, 3.60), (x + 0.18, 0.20, 3.72), (x + 0.30, 0.02, 3.70), (x + 0.37, 0, 3.62)],
        0.012,
        "rubber",
        8,
    )
    part("exhaust")
    pipe(
        [(x + 0.15, 0.50, 3.02), (x + 0.15, 0.68, 3.03), (x + 0.13, 0.80, 3.14), (x + 0.05, 0.86, 3.30)],
        0.095,
        "hot",
        18,
        6,
    )
    for k in range(5):
        lathe(
            (x + 0.15, 0.53 + k * 0.035, 3.02),
            (0, 1, 0),
            [(0, 0.098), (0.010, 0.122), (0.020, 0.122), (0.030, 0.098)],
            "steel",
            24,
        )
    part("fuel")  # one injection pump for each cylinder
    box((x, -0.70, 2.14), (0.26, 0.20, 0.18), "cast", 0.03)
    lathe(
        (x, -0.70, 2.23),
        (0, 0, 1),
        [(0, 0.085), (0.16, 0.085), (0.18, 0.06), (0.26, 0.06), (0.28, 0.035), (0.33, 0.035)],
        "steel",
        20,
    )
    bolts((x, -0.70, 2.23), (0, 0, 1), 0.105, 4, 0.018)
    pipe([(x, -0.70, 2.54), (x, -0.71, 2.70), (x + 0.05, -0.62, 3.02), (x + 0.06, -0.36, 3.16)], 0.018, "brass", 10)


def rails():
    part("fuel")
    pipe([(-2.3, -0.80, 2.02), (0, -0.80, 2.02), (2.2, -0.80, 2.02)], 0.035, "brass", 12, 4)
    pipe([(-2.3, -0.80, 1.94), (0, -0.80, 1.94), (2.2, -0.80, 1.94)], 0.022, "steel", 10, 4)
    lathe(
        (2.28, -0.86, 1.60),
        (0, 0, 1),
        [(0, 0.06), (0.04, 0.10), (0.34, 0.10), (0.36, 0.12), (0.42, 0.12), (0.44, 0.05)],
        "steel",
        24,
    )
    pipe([(2.2, -0.80, 2.02), (2.26, -0.83, 2.06), (2.28, -0.86, 2.0)], 0.030, "brass")
    part("sensors")
    pipe([(-2.2, 0, 3.64), (0, 0, 3.64), (2.2, 0, 3.64)], 0.035, "black", 10, 4)
    pipe([(-2.2, 0, 3.64), (-2.4, -0.2, 3.6), (-2.5, -0.55, 3.0), (-2.5, -0.72, 2.3)], 0.030, "black", 10)
    part("exhaust")
    pipe(
        [
            (2.24, 0.88, 3.40),
            (1, 0.88, 3.42),
            (-1, 0.88, 3.46),
            (-2.2, 0.86, 3.50),
            (-2.75, 0.60, 3.55),
            (-2.98, 0.34, 3.56),
        ],
        [0.15, 0.165, 0.18, 0.19, 0.18, 0.15],
        "hot",
        24,
        8,
    )
    for x in (2.24, 1.48, 0.74, 0, -0.74, -1.48, -2.1):
        lathe((x - 0.02, 0.88, 3.41 + (2.24 - x) * 0.02), (1, 0, 0), [(0, 0.21), (0.05, 0.21)], "cast", 28, 0.006)


def turbo():
    part("turbo")
    x, z = -3.02, 3.56
    box((x, 0, 3.14), (0.5, 0.62, 0.22), "cast", 0.05)

    def snail(y, r0, grow, r, mat, end):
        turns = [(k, math.radians(end - 330 * (1 - k))) for k in np.linspace(0, 1, 15)]
        pipe(
            [(x + (r0 + grow * k) * math.cos(a), y, z + (r0 + grow * k) * math.sin(a)) for k, a in turns],
            np.linspace(r * 0.5, r, 15),
            mat,
            18,
            3,
        )

    snail(0.26, 0.22, 0.10, 0.135, "hot", 180)
    snail(-0.28, 0.26, 0.12, 0.145, "steel", 270)
    lathe(
        (x, 0.12, z),
        (0, 1, 0),
        [(0, 0.20), (0.06, 0.27), (0.26, 0.27), (0.32, 0.16), (0.44, 0.16), (0.46, 0.20), (0.50, 0.20)],
        "hot",
        36,
    )
    lathe((x, 0.10, z), (0, -1, 0), [(0, 0.17), (0.24, 0.17)], "cast", 28)
    bolts((x, 0.12, z), (0, -1, 0), 0.225, 12, 0.016)
    lathe((x, -0.13, z), (0, -1, 0), [(0, 0.27), (0.04, 0.31), (0.22, 0.31), (0.28, 0.22), (0.40, 0.20)], "steel", 36)
    pipe(
        [
            (x, 0.62, z),
            (x, 0.86, z + 0.04),
            (x - 0.02, 1.0, z + 0.3),
            (x - 0.02, 1.02, z + 0.9),
            (x - 0.02, 1.02, z + 1.7),
        ],
        0.19,
        "hot",
        24,
    )
    ring((x - 0.02, 1.02, z + 0.62), (0, 0, 1), 0.26, 0.06)
    part("filter")
    lathe((x, -0.53, z), (0, -1, 0), [(0, 0.21), (0.05, 0.24), (0.10, 0.42), (0.14, 0.44), (0.16, 0.44)], "paint", 40)
    for k in range(9):
        lathe(
            (x, -0.70 - k * 0.045, z),
            (0, -1, 0),
            [(0, 0.43), (0.022, 0.43), (0.024, 0.36), (0.044, 0.36)],
            "black" if k % 2 else "cast",
            40,
        )
    lathe((x, -1.105, z), (0, -1, 0), [(0, 0.45), (0.05, 0.45), (0.09, 0.38), (0.11, 0.12), (0.13, 0.10)], "paint", 40)
    bolts((x, -1.15, z), (0, -1, 0), 0.40, 8, 0.02)


def cooler():
    part("cooler")
    box((-3.22, 0, 2.36), (0.84, 1.06, 0.82), "cast", 0.04)
    for z in (2.80, 1.93):
        box((-3.22, 0, z), (0.92, 1.14, 0.07), "cast", 0.015)
    for k in range(13):
        box((-3.22, -0.55, 2.04 + k * 0.054), (0.74, 0.03, 0.018), "brass", 0.004, 1)
        box((-3.65, 0, 2.04 + k * 0.054), (0.03, 0.92, 0.018), "brass", 0.004, 1)
    for x in (-3.61, -2.83):
        for z in np.arange(2.02, 2.75, 0.12):
            rod((x, -0.54, z), (x, -0.60, z), 0.02, "steel", 6)
    part("airpipe")
    pipe(
        [(-3.02, -0.30, 3.20), (-3.05, -0.28, 3.05), (-3.12, -0.16, 2.92), (-3.16, -0.05, 2.82)],
        [0.15, 0.16, 0.20, 0.24],
        "steel",
        20,
    )
    pipe(
        [(-2.80, 0.40, 2.3), (-2.62, 0.62, 2.36), (-2.3, 0.74, 2.40), (0, 0.74, 2.40), (2.2, 0.74, 2.40)],
        0.15,
        "paint",
        20,
        5,
    )
    for x in CYL:
        pipe(
            [(x - 0.15, 0.74, 2.46), (x - 0.15, 0.70, 2.70), (x - 0.15, 0.52, 2.86), (x - 0.15, 0.40, 2.88)],
            0.085,
            "paint",
            14,
            5,
        )


def pump(at, r, mat="cast"):
    x, y, z = at
    lathe(
        at,
        (-1, 0, 0),
        [(0, r * 0.75), (0.10, r * 0.75), (0.12, r), (0.28, r), (0.32, r * 0.7), (0.36, r * 0.35), (0.40, r * 0.35)],
        mat,
        28,
    )
    bolts((x - 0.28, y, z), (-1, 0, 0), r * 0.82, 8, 0.017)
    pipe([(x - 0.20, y, z + r * 0.8), (x - 0.20, y, z + r * 1.5), (x - 0.18, y, z + r * 2.0)], r * 0.36, mat, 16)


def pumps():
    part("sea_pump")
    pump((-2.58, -0.34, 1.12), 0.235, "brass")
    pipe(
        [(-2.98, -0.34, 1.12), (-3.25, -0.36, 1.10), (-3.38, -0.42, 0.9), (-3.40, -0.46, 0.5)],
        0.085,
        "brass",
        18,
        flange="brass",
    )
    pipe(
        [
            (-2.76, -0.34, 1.58),
            (-2.80, -0.42, 1.72),
            (-3.05, -0.64, 1.80),
            (-3.42, -0.70, 1.95),
            (-3.46, -0.62, 2.14),
            (-3.46, -0.54, 2.2),
        ],
        0.070,
        "brass",
        16,
    )
    part("water_pump")
    pump((-2.58, 0.30, 1.20), 0.20)
    pipe(
        [
            (-2.76, 0.30, 1.60),
            (-2.72, 0.50, 1.82),
            (-2.50, 0.68, 1.96),
            (-1.9, 0.72, 2.02),
            (0, 0.72, 2.06),
            (2.1, 0.72, 2.06),
        ],
        0.060,
        "cast",
        14,
        5,
    )
    part("oil_pump")
    pump((-2.58, -0.02, 0.80), 0.15, "steel")


def oil():
    part("oil_filter")
    box((-3.72, -0.98, 0.52), (0.78, 0.40, 0.08), "cast", 0.02)
    for x in (-4.04, -3.40):
        box((x, -0.98, 0.28), (0.06, 0.34, 0.42), "cast", 0.01)
    for x in (-3.92, -3.52):
        lathe(
            (x, -0.98, 0.56),
            (0, 0, 1),
            [
                (0, 0.10),
                (0.05, 0.165),
                (0.62, 0.165),
                (0.64, 0.19),
                (0.70, 0.19),
                (0.72, 0.15),
                (0.78, 0.06),
                (0.84, 0.06),
            ],
            "paint",
            28,
        )
        bolts((x, -0.98, 1.26), (0, 0, 1), 0.165, 8, 0.016)
        gauge((x, -1.15, 1.02), r=0.065)
    pipe([(-3.92, -0.80, 0.72), (-3.72, -0.70, 0.72), (-3.52, -0.80, 0.72)], 0.05, "steel")
    rod((-3.72, -1.02, 0.86), (-3.72, -1.20, 0.86), 0.05, "steel")
    rod((-3.72, -1.18, 0.86), (-3.60, -1.18, 1.02), 0.018, "red", 10)
    pipe([(-3.52, -0.82, 0.68), (-3.2, -0.72, 0.62), (-2.85, -0.50, 0.60), (-2.45, -0.3, 0.60)], 0.05, "steel")
    part("oil_cooler")
    lathe(
        (-1.55, -1.12, 0.62),
        (1, 0, 0),
        [
            (0, 0.10),
            (0.03, 0.20),
            (0.12, 0.23),
            (0.13, 0.27),
            (0.18, 0.27),
            (0.19, 0.22),
            (2.10, 0.22),
            (2.11, 0.27),
            (2.16, 0.27),
            (2.17, 0.23),
            (2.26, 0.20),
            (2.29, 0.10),
        ],
        "brass",
        32,
    )
    for x, s in ((-1.40, -1), (0.64, 1)):
        bolts((x, -1.12, 0.62), (s, 0, 0), 0.248, 12, 0.015)
    for x in (-1.0, 0.25):
        box((x, -1.12, 0.36), (0.14, 0.42, 0.30), "cast", 0.02)
    for x in (-1.1, 0.35):
        pipe([(x, -1.12, 0.82), (x, -1.12, 1.0), (x, -0.95, 1.05), (x, -0.70, 1.0)], 0.05, "steel")


def drive():
    part("flywheel")
    lathe(
        (2.46, 0, CRANK_Z),
        (1, 0, 0),
        [
            (0, 0.30),
            (0.03, 0.74),
            (0.05, 0.80),
            (0.20, 0.80),
            (0.22, 0.74),
            (0.23, 0.52),
            (0.16, 0.48),
            (0.16, 0.26),
            (0.26, 0.24),
            (0.30, 0.24),
        ],
        "steel",
        72,
    )
    for a in np.arange(90) * 2 * math.pi / 90:
        box((2.585, 0.81 * math.cos(a), CRANK_Z + 0.81 * math.sin(a)), (0.12, 0.022, 0.03), "steel", 0, 1, (a, 0, 0))
    bolts((2.70, 0, CRANK_Z), (1, 0, 0), 0.37, 10, 0.030)
    part("clutch")
    lathe(
        (2.76, 0, CRANK_Z),
        (1, 0, 0),
        [
            (0, 0.40),
            (0.08, 0.40),
            (0.09, 0.34),
            (0.14, 0.34),
            (0.15, 0.44),
            (0.23, 0.44),
            (0.24, 0.34),
            (0.29, 0.34),
            (0.30, 0.40),
            (0.40, 0.40),
        ],
        "rubber",
        40,
    )
    bolts((2.80, 0, CRANK_Z), (-1, 0, 0), 0.37, 12, 0.02, "brass")
    part("gearbox")
    box((3.86, 0, 1.18), (1.26, 1.50, 1.42), "paint", 0.12, 4)
    box((3.86, 0, 1.22), (1.36, 1.66, 0.10), "cast", 0.02)
    box((3.86, 0, 0.56), (1.40, 1.70, 0.12), "cast", 0.02)
    box((3.86, 0, 1.94), (0.66, 0.80, 0.12), "cast", 0.03)
    for x in np.arange(3.40, 4.4, 0.31):
        for s in (-1, 1):
            box((x, s * 0.77, 0.88), (0.05, 0.08, 0.54), "paint", 0.015)
            rod((x + 0.02, s * 0.80, 1.26), (x + 0.02, s * 0.80, 1.33), 0.030, "steel", 6)
    lathe((4.48, 0, 0.98), (1, 0, 0), [(0, 0.40), (0.06, 0.40), (0.08, 0.30), (0.18, 0.28)], "cast", 36)
    bolts((4.54, 0, 0.98), (1, 0, 0), 0.35, 10, 0.024)
    for x in (3.62, 3.86, 4.10):
        gauge((x, -0.74, 1.60))
    part("servo")  # turns the propeller blades
    lathe(
        (3.16, -0.42, 2.12), (1, 0, 0), [(0, 0.07), (0.02, 0.12), (0.62, 0.12), (0.64, 0.07), (0.70, 0.04)], "steel", 24
    )
    rod((3.86, -0.42, 2.12), (4.36, -0.42, 2.12), 0.035, "steel")
    box((4.40, -0.42, 2.02), (0.08, 0.10, 0.34), "cast", 0.02)
    box((3.46, -0.42, 1.98), (0.3, 0.2, 0.14), "cast", 0.02)
    pipe(
        [(3.3, -0.42, 2.23), (3.3, -0.46, 2.38), (3.56, -0.52, 2.42), (3.8, -0.48, 2.24), (3.84, -0.40, 1.98)],
        0.022,
        "brass",
    )
    part("shaft")
    lathe(
        (4.56, 0, 0.98),
        (1, 0, 0),
        [(0, 0.24), (0.07, 0.24), (0.08, 0.13), (1.52, 0.13), (1.53, 0.22), (1.67, 0.22), (1.68, 0.13), (3.9, 0.13)],
        "steel",
        36,
    )
    for x, s in ((6.23, 1), (6.09, -1)):
        bolts((x, 0, 0.98), (s, 0, 0), 0.18, 8, 0.02)
    for name, x, w in (("thrust", 5.02, 0.46), ("bearing1", 5.72, 0.30), ("bearing2", 7.05, 0.30)):
        part(name)
        lathe((x - w / 2, 0, 0.98), (1, 0, 0), [(0, 0.20), (0.02, 0.31), (w - 0.02, 0.31), (w, 0.20)], "paint", 36)
        box((x, 0, 0.62), (w, 0.74, 0.46), "paint", 0.04)
        box((x, 0, 0.40), (w + 0.16, 1.0, 0.08), "cast", 0.015)
        box((x, 0, 0.98), (w + 0.02, 0.76, 0.06), "cast", 0.01)
        box((x, 0, 0.20), (w + 0.10, 0.9, 0.34), "cast", 0.03)
        lathe((x, 0, 1.28), (0, 0, 1), [(0, 0.05), (0.07, 0.05), (0.09, 0.07), (0.12, 0.07)], "brass", 16)
        for a in (-w / 2 - 0.02, w / 2 + 0.02):
            for b in (-0.42, 0.42):
                rod((x + a, b, 0.44), (x + a, b, 0.50), 0.03, "steel", 6)
        for s in (-1, 1):
            rod((x, s * 0.34, 1.0), (x, s * 0.34, 1.08), 0.026, "steel", 6)


def stern():
    part("stern")
    lathe(
        (7.72, 0, 0.98),
        (1, 0, 0),
        [(0, 0.28), (0.05, 0.40), (0.12, 0.40), (0.14, 0.26), (0.60, 0.24), (0.66, 0.20)],
        "cast",
        36,
    )
    bolts((7.72, 0, 0.98), (-1, 0, 0), 0.34, 12, 0.022)
    box((7.80, 0, 1.1), (0.08, 2.6, 2.2), "cast", 0.03)
    part("propeller")
    lathe(
        (8.42, 0, 0.98),
        (1, 0, 0),
        [(0, 0.20), (0.04, 0.25), (0.44, 0.25), (0.60, 0.17), (0.72, 0.05), (0.73, 0.001)],
        "brass",
        40,
    )
    for b in range(4):
        turn, v = Matrix.Rotation(b * math.pi / 2 + 0.5, 3, "X"), []
        rr, cc = np.linspace(0.20, 1.06, 14), np.linspace(-1, 1, 11)
        for side in (1, -1):
            for r in rr:
                k = (r - 0.20) / 0.86
                chord, a = 0.10 + 0.62 * math.sin(math.pi * min(0.97, k * 0.80 + 0.17)), math.radians(62 - 34 * k)
                for c in cc:
                    w, t = c * chord * 0.52 + 0.10 * k * k, 0.035 * (1 - k * 0.75) * (1 - c * c) + 0.003
                    v.append(
                        turn
                        @ Vector(
                            (w * math.cos(a) + side * t * math.sin(a), w * math.sin(a) - side * t * math.cos(a), r)
                        )
                        + Vector((8.66, 0, 0.98))
                    )
        n, m = len(rr), len(cc)
        f = [
            (i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for i in range(n - 1) for j in range(m - 1)
        ]
        solid(v, f + [tuple(q + n * m for q in p[::-1]) for p in f], "brass")
        lathe(
            turn @ Vector((0, 0, 0.22)) + Vector((8.66, 0, 0.98)),
            turn @ Vector((0, 0, 1)),
            [(0, 0.15), (0.04, 0.15), (0.05, 0.12)],
            "brass",
            24,
        )


def room():
    part("panel")
    box((-5.10, 0.30, 0.70), (1.15, 0.30, 1.30), "cast", 0.04)
    box((-5.10, 0.28, 1.62), (1.20, 0.22, 0.62), "black", 0.05, 3, (-0.16, 0, 0))
    for i in range(4):
        gauge((-5.48 + i * 0.255, 0.155, 1.74), (0, -1, 0.16), 0.085)
    box((-5.26, 0.15, 1.48), (0.56, 0.02, 0.20), "glass", 0.01, 1, (-0.16, 0, 0))
    for i, mat in enumerate(("red", "lamp", "brass")):
        rod((-4.86 + i * 0.09, 0.17, 1.47), (-4.86 + i * 0.09, 0.12, 1.475), 0.025, mat)
    part("air_bottles")
    for x in (1.0, 1.62):
        lathe(
            (x, 1.95, 0.16),
            (0, 0, 1),
            [(0, 0.12), (0.04, 0.22), (0.12, 0.27), (1.50, 0.27), (1.62, 0.20), (1.68, 0.08), (1.80, 0.08)],
            "paint",
            32,
        )
        rod((x, 1.95, 1.96), (x, 1.95, 2.04), 0.07, "red")
        for z in (0.5, 1.2):
            lathe((x, 1.95, z), (0, 0, 1), [(0, 0.285), (0.06, 0.285)], "cast", 32)
    pipe([(1.0, 1.95, 2.0), (1.3, 1.95, 2.16), (1.62, 1.95, 2.0)], 0.03, "brass")
    pipe([(1.3, 1.95, 2.14), (1.3, 1.6, 2.3), (1.2, 1.1, 2.25), (1.1, 0.8, 2.2)], 0.035, "brass")
    box((1.31, 1.95, 0.12), (1.3, 0.7, 0.08), "cast", 0.02)
    part("day_tank")
    box((-0.95, 2.05, 2.00), (1.50, 0.80, 1.10), "cast", 0.06, 3)
    for x in (-1.6, -0.3):
        for s in (-1, 1):
            box((x, 2.05 + s * 0.33, 0.75), (0.08, 0.08, 1.42), "cast", 0.01)
    rod((-1.56, 1.60, 1.6), (-1.56, 1.60, 2.45), 0.03, "glass")
    for x in (-1.3, -0.95, -0.6, -0.35):
        box((x, 1.635, 2.0), (0.04, 0.04, 1.0), "cast", 0.01)
    pipe(
        [(-0.5, 1.75, 1.46), (-0.5, 1.60, 1.30), (-0.4, 1.2, 1.5), (-0.3, 0.85, 1.95), (-0.2, 0.70, 2.0)],
        0.035,
        "brass",
    )


def genset(at, name):
    """A generator set: a small six-cylinder engine drives an alternator."""
    part(name)
    ox, oy, oz = at

    def p(x, y, z):
        return (ox + x, oy + y, oz + z)

    for y in (-0.36, 0.36):
        box(p(0, y, 0.12), (3.1, 0.12, 0.18), "cast", 0.02)
    for x in (-1.4, -0.5, 0.4, 1.4):
        box(p(x, 0, 0.12), (0.10, 0.72, 0.12), "cast", 0.01)
    box(p(-0.55, 0, 0.36), (1.5, 0.50, 0.26), "cast", 0.05)
    box(p(-0.55, 0, 0.72), (1.56, 0.56, 0.50), "paint", 0.05)
    box(p(-0.55, 0, 1.06), (1.52, 0.42, 0.20), "cast", 0.03)
    for i in range(6):
        x = -1.18 + i * 0.25
        box(p(x, 0, 1.22), (0.21, 0.36, 0.14), "paint", 0.04, 3)
        lathe(p(x, -0.285, 0.66), (0, -1, 0), [(0, 0.085), (0.02, 0.085), (0.03, 0.06)], "cast", 18)
        pipe([p(x, 0.2, 1.10), p(x, 0.32, 1.12), p(x, 0.36, 1.2)], 0.035, "hot", 10, 4)
        pipe([p(x, -0.30, 0.92), p(x, -0.32, 1.05), p(x, -0.14, 1.26)], 0.010, "brass", 6, 4)
    pipe([p(0.15, 0.36, 1.20), p(-0.6, 0.36, 1.22), p(-1.2, 0.34, 1.26), p(-1.36, 0.2, 1.34)], 0.065, "hot", 14, 5)
    lathe(
        p(-1.40, 0.12, 1.36),
        (0, -1, 0),
        [(0, 0.10), (0.05, 0.15), (0.16, 0.15), (0.20, 0.08), (0.26, 0.12), (0.30, 0.17), (0.40, 0.17), (0.44, 0.10)],
        "steel",
        24,
    )
    lathe(p(-1.40, -0.33, 1.36), (0, -1, 0), [(0, 0.10), (0.04, 0.17), (0.26, 0.17), (0.29, 0.10)], "black", 24)
    lathe(p(-1.35, 0, 0.62), (-1, 0, 0), [(0, 0.12), (0.06, 0.22), (0.10, 0.22), (0.12, 0.06)], "black", 24)
    for x in (-0.9, -0.7):
        lathe(p(x, -0.40, 0.42), (0, 0, 1), [(0, 0.05), (0.03, 0.075), (0.24, 0.075), (0.28, 0.05)], "red", 16)
    lathe(
        p(0.24, 0, 0.72),
        (1, 0, 0),
        [
            (0, 0.30),
            (0.10, 0.30),
            (0.12, 0.37),
            (0.18, 0.40),
            (0.92, 0.40),
            (0.98, 0.36),
            (1.14, 0.34),
            (1.18, 0.26),
            (1.22, 0.10),
        ],
        "paint",
        40,
    )
    for k in range(6):
        lathe(p(0.50 + k * 0.09, 0, 0.72), (1, 0, 0), [(0, 0.415), (0.03, 0.415)], "cast", 40)
    for y in (-0.26, 0.26):
        box(p(0.80, y, 0.28), (0.80, 0.10, 0.22), "cast", 0.02)
    box(p(0.80, 0, 1.24), (0.62, 0.46, 0.30), "cast", 0.04)
    box(p(0.80, -0.24, 1.24), (0.50, 0.03, 0.22), "black", 0.01)
    for k in range(3):
        gauge(p(0.66 + k * 0.14, -0.255, 1.26), r=0.05)


def inside():
    """The moving parts, stored at the origin. The app and the pictures put them in place."""
    part("crank")
    for x, a in zip(CYL, ANGLE):
        y, z = THROW * math.sin(a), THROW * math.cos(a)
        rod((x - 0.115, y, z), (x + 0.115, y, z), 0.115, "steel", 24)
        for s in (-1, 1):
            box((x + s * 0.155, y * 0.30, z * 0.30), (0.075, 0.30, 0.74), "cast", 0.05, 2, (-a, 0, 0))
            box((x + s * 0.155, -y * 0.95, -z * 0.95), (0.080, 0.48, 0.20), "cast", 0.05, 2, (-a, 0, 0))
    for x in [CYL[0] - 0.37 + 0.74 * i for i in range(7)]:
        rod((x - 0.18, 0, 0), (x + 0.18, 0, 0), 0.135, "steel", 24)
    part("piston")
    rings = [(h + d, r) for h in (0.225, 0.28, 0.335) for d, r in ((0, 0.238), (0.020, 0.238), (0.025, 0.255))]
    lathe(
        (0, 0, -0.16),
        (0, 0, 1),
        [(0, 0.235), (0.02, 0.255), (0.22, 0.255), *rings, (0.42, 0.250), (0.425, 0.21), (0.38, 0.12), (0.40, 0.001)],
        "steel",
        40,
    )
    rod((-0.2, 0, 0), (0.2, 0, 0), 0.06, "brass")
    part("rod")
    lathe((-0.055, 0, 0), (1, 0, 0), [(0, 0.10), (0.11, 0.10)], "cast", 24)
    box((0, 0, -0.42), (0.075, 0.13, 0.66), "cast", 0.03)
    lathe((-0.06, 0, -ROD), (1, 0, 0), [(0, 0.18), (0.12, 0.18)], "cast", 28)
    for s in (-1, 1):
        rod((0, s * 0.165, -ROD - 0.08), (0, s * 0.165, -ROD + 0.10), 0.028, "steel", 8)
    part("liner")
    v = [(0.265 * math.cos(a), 0.265 * math.sin(a), z) for z in (1.70, 2.62) for a in np.arange(40) * math.pi / 20]
    solid(v, [(j, (j + 1) % 40, 40 + (j + 1) % 40, 40 + j) for j in range(40)], "glass")


INSIDE = ("crank", "piston", "rod", "liner")


def join(name, shapes, d):
    """One object for each part."""
    V, F, K, slots = [], [], [], list(M.values())
    for o in shapes:
        me = o.evaluated_get(d).to_mesh()
        n = len(V)
        V += [tuple(v.co) for v in me.vertices]
        F += [[i + n for i in p.vertices] for p in me.polygons]
        K += [slots.index(o.data.materials[0])] * len(me.polygons)
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    for m in slots:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", K)
    b = bmesh.new()
    b.from_mesh(me)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    b.to_mesh(me)
    b.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(36))
    o = bpy.data.objects.new(name, me)
    S.collection.objects.link(o)
    return o


def build():
    frame_and_block()
    for i, x in enumerate(CYL):
        cylinder(i, x)
    for f in (rails, turbo, cooler, pumps, oil, drive, stern, room):
        f()
    genset((4.1, 2.35, 0), "gen_port")
    genset((7.5, 2.35, 0), "gen_starboard")
    inside()
    bpy.context.view_layer.update()
    d = bpy.context.evaluated_depsgraph_get()
    parts = {k: join(k, v, d) for k, v in PARTS.items()}
    for v in PARTS.values():
        for o in v:
            bpy.data.objects.remove(o)
    return parts


OB = build()


# ---------- the app's copy
def export():
    """Triangles with place, normal and material. Corners deep inside the engine are stored darker."""
    V, F = [], []
    for k, o in OB.items():
        if k not in INSIDE:
            n = len(V)
            V += [v.co.copy() for v in o.data.vertices]
            F += [[i + n for i in p.vertices] for p in o.data.polygons]
    tree, rays = BVHTree.FromPolygons(V, F), np.random.default_rng(1).normal(size=(24, 3))
    rays = [Vector(r).normalized() for r in rays]
    ids, out = [v[0] for v in MATS.values()], {}
    for k, o in OB.items():
        me, rows, seen = o.data, [], {}
        me.calc_loop_triangles()
        for t in me.loop_triangles:
            m = ids[t.material_index]
            for i, n in zip(t.vertices, t.split_normals):
                n, p = Vector(n), me.vertices[i].co
                key = (i, round(n.x, 1), round(n.y, 1), round(n.z, 1))
                if key not in seen:
                    near = (
                        []
                        if k in INSIDE
                        else [tree.ray_cast(p + n * 0.006, r if n.dot(r) > 0 else -r, 0.55)[3] for r in rays]
                    )
                    seen[key] = sum(0 if q is None else 1 - q / 0.55 for q in near) / len(rays)
                rows.append((p.x, p.z, -p.y, n.x, n.z, -n.y, m + min(0.94, seen[key] * 1.25), float(m == 7)))
        out[k], order = np.unique(
            np.array(rows, np.float32), axis=0, return_inverse=True
        )  # corners used by several triangles are stored once
        out[k + "_order"] = order.reshape(-1).astype(np.uint32)
        print(k, len(rows))
    np.savez_compressed(ROOT / "src/noxprint/ship3d.npz", **out)
    print("total", sum(len(v) for k, v in out.items() if k.endswith("_order")))


# ---------- pictures
def area(at, to, size, colour, watts):
    lamp = bpy.data.lights.new("area", "AREA")
    lamp.shape, lamp.color, lamp.energy = "RECTANGLE", colour, watts
    lamp.size, lamp.size_y = size
    o = bpy.data.objects.new("area", lamp)
    o.location, o.rotation_euler = at, (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    S.collection.objects.link(o)
    return o


def studio(percent):
    w = bpy.data.worlds.new("night")
    S.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.004, 0.012, 0.018, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.7
    bpy.ops.mesh.primitive_plane_add(size=160)
    bpy.context.object.data.materials.append(material("floor", (0.006, 0.012, 0.016), 0, 0.16, 0))
    o = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    S.collection.objects.link(o)
    S.camera, r, c = o, S.render, S.cycles
    r.engine = "CYCLES"
    c.samples, c.use_denoising, c.max_bounces = (128 if percent > 60 else 24), True, 6
    p = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            p.compute_device_type = kind
            p.refresh_devices()
            c.device = "GPU"
            break
        except TypeError:
            pass
    for q in p.devices:
        q.use = q.type != "CPU"
    print("drawn by", p.compute_device_type, [q.name for q in p.devices if q.use])
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, percent
    S.view_settings.view_transform = "AgX"
    S.view_settings.look = "AgX - Punchy"
    return o


def aim(cam, eye, at, mm):
    cam.location, cam.rotation_euler = eye, (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens, cam.data.clip_end = mm, 300
    bpy.context.view_layer.update()


def seen_at(cam, places):
    """Where each place lies in the picture: 0 to 1 from the left and from the top."""
    out = {}
    for k, p in places.items():
        q = world_to_camera_view(S, cam, Vector(p))
        out[k] = [round(q.x, 4), round(1 - q.y, 4)]
    return out


AWAY = {
    "filter": (-1.5, -3.4, -2.75),
    "turbo": (-1.5, 0.5, 0.55),
    "cooler": (-2.2, -0.2, -0.5),
    "sea_pump": (-1.3, -2.1, -0.30),
    "airpipe": (0, 0, 0),
    "water_pump": (-0.3, 0, 0),
}
HIDDEN = ("oil_filter", "panel", "oil_cooler", "air_bottles", "day_tank", "gen_port", "gen_starboard")
DRIVE = ("gearbox", "servo", "shaft", "thrust", "bearing1", "bearing2", "stern", "propeller")


def ghost():
    """Only the edges glow, like glass in an X-ray."""
    m = bpy.data.materials.new("ghost")
    m.use_nodes = True
    n, links = m.node_tree.nodes, m.node_tree.links
    n.remove(n["Principled BSDF"])
    edge, power, glow, clear, mix = (
        n.new(f"ShaderNode{k}") for k in ("LayerWeight", "Math", "Emission", "BsdfTransparent", "AddShader")
    )
    edge.inputs["Blend"].default_value = 0.30
    power.operation, power.inputs[1].default_value = "MULTIPLY", 0.34
    glow.inputs["Color"].default_value = (0.10, 0.62, 0.78, 1)
    links.new(edge.outputs["Facing"], power.inputs[0])
    links.new(power.outputs[0], glow.inputs["Strength"])
    links.new(glow.outputs[0], mix.inputs[0])
    links.new(clear.outputs[0], mix.inputs[1])
    links.new(mix.outputs[0], n["Material Output"].inputs["Surface"])
    return m


def pistons(show):
    """Puts the six pistons and rods at their crank angles. Returns the height of each piston pin."""
    heights = []
    for x, a in zip(CYL, ANGLE):
        z = CRANK_Z + THROW * math.cos(a) + math.sqrt(ROD**2 - (THROW * math.sin(a)) ** 2)
        heights.append(z)
        if show:
            for k, turn in (("piston", 0), ("rod", math.asin(THROW * math.sin(a) / ROD)), ("liner", 0)):
                o = bpy.data.objects.new(k, OB[k].data)
                o.location, o.rotation_euler.x = (x, 0, 0 if k == "liner" else z), turn
                S.collection.objects.link(o)
    return heights


def pictures(out, percent, want):
    cam, file = studio(percent), out / "ship_spots.json"
    spots = json.loads(file.read_text()) if file.exists() else {}
    for k in INSIDE:
        OB[k].hide_render = True
    lamps = [
        area((1, -7, 7), (1, 0, 1.4), (9, 1.4), (1, 0.95, 0.86), 1500),
        area((-8, -2.5, 3.4), (-1, 0, 2), (1.2, 5), (1, 0.48, 0.20), 1000),
        area((10, 4, 5), (3, 0, 1.6), (1.4, 7), (0.20, 0.70, 1), 1300),
        area((1, 6, 6), (1, 0, 2), (10, 1), (0.45, 0.85, 1), 1300),
    ]

    def save(name):
        S.render.filepath = str(out / f"{name}.png")
        bpy.ops.render.render(write_still=True)
        file.write_text(json.dumps(spots, indent=1))
        print("saved", name)

    if "room" in want:
        aim(cam, (-3.6, -14.5, 4.6), (1.2, 0.4, 1.55), 42)
        save("room")
    if "parts" in want:
        for k, d in AWAY.items():
            OB[k].location = d
        for k in (*HIDDEN, *DRIVE):
            OB[k].hide_render = True
        aim(cam, (-14.6, -10.9, 4.9), (-0.75, -2.05, 1.65), 45)
        spots["parts"] = seen_at(
            cam,
            {
                "Air filter blocked": (-4.52, -4.4, 0.81),
                "Turbine worn": (-4.52, 0.5, 4.11),
                "Air cooler dirty": (-5.42, -0.2, 1.86),
                "Water pump fault": (-4.05, -2.44, 0.82),
            },
        )
        save("parts")
        for k in OB:
            OB[k].location = (0, 0, 0)
        for k in (*HIDDEN, *DRIVE):
            OB[k].hide_render = False
    if "xray" in want:
        glass = ghost()
        S.cycles.transparent_max_bounces = 64
        for k in ("block", "doors", "sump", "fuel", "sensors", "airpipe", "liner", *(f"head{i + 1}" for i in range(6))):
            for i in range(len(OB[k].data.materials)):
                OB[k].data.materials[i] = glass
        for k in (*HIDDEN, "stern", "propeller"):
            OB[k].hide_render = True
        heights = pistons(True)
        OB["crank"].hide_render, OB["crank"].location = False, (0, 0, CRANK_Z)
        aim(cam, (0.35, -15.6, 2.7), (0.35, 0, 1.22), 44)
        spots["xray"] = seen_at(
            cam, {f"Cylinder {i + 1}": (x, -0.25, z + 0.05) for i, (x, z) in enumerate(zip(CYL, heights))}
        )
        spots["xray_top"] = seen_at(cam, {f"Cylinder {i + 1}": (x, -0.25, 3.5) for i, x in enumerate(CYL)})
        save("xray_ship")
    if "fleet" in want:
        for o in S.collection.objects:
            o.hide_render = o.type == "MESH" and o.name != "Plane"
        good = OB["gen_port"].data.copy()
        good.transform(Matrix.Translation((-4.1, -2.35, 0)))
        bad, glow = good.copy(), material("glow", (0.55, 0.02, 0.01), 0, 0.4, 0.5)
        b = glow.node_tree.nodes["Principled BSDF"]
        b.inputs["Emission Color"].default_value = (1, 0.06, 0.02, 1)
        b.inputs["Emission Strength"].default_value = 0.55
        for i in range(len(bad.materials)):
            bad.materials[i] = glow
        failed = set(np.random.default_rng(4).permutation(100)[:13].tolist())  # 13 in 100 fail in an average year
        for i in range(100):
            o = bpy.data.objects.new("genset", bad if i in failed else good)
            o.location = ((i % 10 - 4.5) * 3.5, (i // 10 - 4.5) * 2.3, 0)
            S.collection.objects.link(o)
        for lamp in lamps:
            lamp.data.energy *= 9
            lamp.location = Vector(lamp.location) * 3.2
        aim(cam, (-32, -44, 40), (11.6, -9.6, 0), 34)
        save("fleet")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    if args[0] == "mesh":
        export()
    else:
        pictures(
            Path(args[0]).resolve(),
            int(args[1]),
            args[2].split(",") if len(args) > 2 else ["room", "parts", "xray", "fleet"],
        )
