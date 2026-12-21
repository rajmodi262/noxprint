"""The Blender machines as light models for the 3D visual of the Power BI report.

Run from the project folder: blender -b --factory-startup -P film/engines_to_powerbi.py -- <ship or a name from MACHINES in inside_parts.py>
Writes powerbi/visual/<name>.json: corners, normals, soft shadows, materials and triangles, packed, with the place of each part in the list."""

import base64
import gzip
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

NAME, BUDGET, RAYS = sys.argv[-1], 120_000, 40
INNER = set()  # parts that only show through glass or cut walls, so nothing around them may darken them


def borrow(file):
    src = Path(f"film/{file}").resolve()
    code = src.read_text(encoding="utf8").split('if __name__ == "__main__":')[0].replace("__file__", f"r'{src}'")
    exec(compile(code, file, "exec"), globals())


borrow("ship_engine.py")
if NAME == "ship":
    parts = {"filter": "filter", "turbo": "turbine", "cooler": "cooler", "sea_pump": "pump", "water_pump": "pump"}
    parts |= {f"head{i}": f"head{i}" for i in range(1, 7)} | {k: "case" for k in ("bed", "sump", "block", "doors")}
    parts |= {k: k for k in ("flywheel", "exhaust", "fuel", "crank", "piston", "rod")}
    pin = CRANK_Z + THROW + ROD  # piston and rod at the top; the visual moves six copies of them
    for k, at in (("crank", (0, 0, CRANK_Z)), ("piston", (0, 0, pin)), ("rod", (0, 0, pin))):
        OB[k].location = at
    things = [(o, parts.get(k, "body")) for k, o in OB.items() if k not in ("liner", *HIDDEN, *DRIVE)]
    PARTS.clear()
    borrow("inside_parts.py")
    valve_train()
    INNER = {"crank", "piston", "rod", *PARTS}
    things += [(o, k) for k, v in PARTS.items() for o in v]
    HUB = {
        "flywheel": (0, 0, CRANK_Z),
        "crank": (0, 0, CRANK_Z),
        "piston": (0, 0, pin),
        "rod": (0, 0, pin),
        "cam": (0, -0.46, 1.66),
        "rocker_in": (0, -0.30, 3.27),
        "rocker_out": (0, -0.30, 3.27),
    }
else:
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    PARTS.clear()
    borrow("inside_parts.py")
    make, HUB = MACHINES[NAME]
    make()
    if NAME == "injector":
        INNER = {f"spray{i + 1}" for i in range(HOLES)}
    things = [(o, k) for k, v in PARTS.items() for o in v]
for o, _ in things:
    o.data.shade_smooth()
    o.data.set_sharp_from_angle(angle=math.radians(32))
bpy.context.view_layer.update()
size = lambda o: len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh().loop_triangles)
total = sum(size(o) for o, _ in things)
for o, _ in things:
    if total > BUDGET and size(o) > 300:
        o.modifiers.new("light", "DECIMATE").ratio = BUDGET / total
graph = bpy.context.evaluated_depsgraph_get()
corner, normal, tri, part, kind = [], [], [], [], []
NUMBER = {m.name: n for n, m in enumerate(M.values())}  # place of a material in the list of the visual
for o, name in things:
    e = o.evaluated_get(graph)
    m, w = e.to_mesh(), np.array(e.matrix_world)
    m.calc_loop_triangles()
    n = len(m.loop_triangles)
    if not n:
        continue
    loops, at = np.empty(3 * n, int), np.empty(3 * len(m.vertices))
    m.loop_triangles.foreach_get("loops", loops)
    m.vertices.foreach_get("co", at)
    to_vertex, nor = np.empty(len(m.loops), int), np.empty(3 * len(m.loops))
    m.loops.foreach_get("vertex_index", to_vertex)
    m.corner_normals.foreach_get("vector", nor)
    at = at.reshape(-1, 3) @ w[:3, :3].T + w[:3, 3]
    nor = nor.reshape(-1, 3) @ np.linalg.inv(w[:3, :3])
    corner.append(at[to_vertex[loops]])
    normal.append(nor[loops] / np.linalg.norm(nor[loops], axis=1, keepdims=True).clip(1e-9))
    slot = np.empty(n, int)
    m.loop_triangles.foreach_get("material_index", slot)
    kind.append(np.array([NUMBER[x.name] for x in o.data.materials])[slot])
    part += [name] * n
    e.to_mesh_clear()
corner, normal, part = np.concatenate(corner), np.concatenate(normal), np.array(part)
low, high = corner.min(0), corner.max(0)
scale = float((high - low).max())
key = np.hstack([np.round((corner - low) / scale * 65535), np.round(normal * 127)]).astype(int)
kind = np.concatenate(kind)
key = np.hstack([key, np.repeat(np.unique(part, return_inverse=True)[1], 3)[:, None], np.repeat(kind, 3)[:, None]])
one, tri = np.unique(key, axis=0, return_inverse=True)
tri = tri.reshape(-1, 3)
at, nor = one[:, :3] / 65535 * scale + low, one[:, 3:6] / 127
inner = np.isin(part, list(INNER))
tree = BVHTree.FromPolygons([Vector(p) for p in at], tri[~inner].tolist())
free_corner = np.zeros(len(at), bool)
free_corner[tri[inner]] = True

# how much open sky each corner sees, so that gaps and joints look dark
rng = np.random.default_rng(1)
open_sky = np.empty(len(at))
base = np.array([[math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z] for z, a in zip(np.sqrt((np.arange(RAYS) + 0.5) / RAYS), np.arange(RAYS) * 2.39996)])  # fmt: skip
for i, (p, n) in enumerate(zip(at, nor)):
    if free_corner[i]:
        open_sky[i] = 0.9
        continue
    n = n / max(1e-9, np.linalg.norm(n))
    u = np.cross(n, (0, 0, 1) if abs(n[2]) < 0.9 else (1, 0, 0))
    u /= np.linalg.norm(u)
    turn = base @ np.array([u, np.cross(n, u), n])
    start = Vector(p + n * 0.004)
    free = 0.0
    for d in turn:
        hit = tree.ray_cast(start, Vector(d), 2.5)[3]
        near = 2.5 if hit is None else hit
        if d[2] < -1e-6:  # the floor
            near = min(near, max(0.0, (p[2] - low[2]) / -d[2]))
        free += min(1, near / 1.6)
    open_sky[i] = free / RAYS
order = np.argsort(part, kind="stable")
tri, part = tri[order], part[order]
names, first, count = np.unique(part, return_index=True, return_counts=True)
pack = lambda a: base64.b64encode(gzip.compress(a.tobytes(), 9, mtime=0)).decode()
v = np.zeros(len(one), [("p", "<u2", 3), ("ao", "<u2"), ("n", "i1", 4)])
v["p"], v["n"][:, :3], v["n"][:, 3], v["ao"] = one[:, :3], one[:, 3:6], one[:, 7], np.round(open_sky * 65535)
out = {
    "low": low.round(4).tolist(),
    "size": round(scale, 5),
    "parts": {str(n): [int(a) * 3, int(b) * 3] for n, a, b in zip(names, first, count)},
    "middle": {str(n): at[tri[part == n]].reshape(-1, 3).mean(0).round(3).tolist() for n in names},
    "hub": {k: [round(float(x), 4) for x in v] for k, v in HUB.items()},
    "corners": pack(v),
    "triangles": pack(tri.astype("<u4")),
}
file = Path(f"powerbi/visual/{NAME}.json")
file.write_text(json.dumps(out))
print("DONE", NAME, "triangles before", total, "after", len(tri), "corners", len(one), "kB", file.stat().st_size // 1000, "low", low.round(2), "high", high.round(2), "sky", open_sky.mean().round(2))  # fmt: skip
