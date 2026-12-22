"""The NOxPrint film, made in Blender without a window.
blender -b -P film/engine_film.py -- <folder> <first> <last> <step> <percent>     (24 pictures a second)

Everything follows from the time t, so any picture can be made alone. It illustrates how the engine and the catalyst work. It shows no measured data."""

import math
import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "film"))
import build_engine as E

HERE = Path(__file__).resolve().parents[1]

E.FINE = 3
FPS, A, B, C, D = 24, 7.0, 13.0, 20.0, 27.0  # ends of the four scenes: assembly, pistons, exhaust, catalyst


def sm(x, a=0.0, b=1.0):
    return (lambda q: q * q * q * (q * (6 * q - 15) + 10))(min(1, max(0, (x - a) / (b - a))))


def mix(a, b, k):
    return np.asarray(a, float) * (1 - k) + np.asarray(b, float) * k


def swap(p):
    return np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1)  # our y is up, Blender's z is up


S = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)  # Blender starts with a cube, a lamp and a camera


# ---------- materials
def material(name, colour, metal, rough, coat=0.0, glow=0.0, bump=0.0, cuts=True):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, links = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.04
    if glow:
        b.inputs["Emission Color"].default_value = (1, 0.20, 0.03, 1)
        b.inputs["Emission Strength"].default_value = glow
    if bump:
        t = n.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = 60
        t.inputs["Detail"].default_value = 6
        u = n.new("ShaderNodeBump")
        u.inputs["Strength"].default_value = bump
        u.inputs["Distance"].default_value = 0.01
        links.new(t.outputs["Fac"], u.inputs["Height"])
        links.new(u.outputs["Normal"], b.inputs["Normal"])
    if not cuts:
        return m
    cut = n.new("ShaderNodeMixShader")
    gone = n.new("ShaderNodeBsdfTransparent")
    pos = n.new("ShaderNodeNewGeometry")
    xyz = n.new("ShaderNodeSeparateXYZ")
    less = n.new("ShaderNodeMath")
    less.operation = "LESS_THAN"
    less.inputs[1].default_value = -99
    edge = n.new("ShaderNodeMath")
    edge.operation = "COMPARE"
    edge.inputs[1].default_value = -99
    edge.inputs[2].default_value = 0.03
    add = n.new("ShaderNodeAddShader")
    ring = n.new("ShaderNodeEmission")
    ring.inputs["Color"].default_value = (1, 0.55, 0.12, 1)
    on = n.new("ShaderNodeMath")
    on.operation = "MULTIPLY"
    on.inputs[1].default_value = 14
    links.new(pos.outputs["Position"], xyz.inputs[0])
    links.new(xyz.outputs["X"], less.inputs[0])
    links.new(xyz.outputs["X"], edge.inputs[0])
    links.new(edge.outputs[0], on.inputs[0])
    links.new(on.outputs[0], ring.inputs["Strength"])
    links.new(b.outputs[0], add.inputs[0])
    links.new(ring.outputs[0], add.inputs[1])
    links.new(less.outputs[0], cut.inputs[0])
    links.new(add.outputs[0], cut.inputs[1])
    links.new(gone.outputs[0], cut.inputs[2])
    links.new(cut.outputs[0], n["Material Output"].inputs["Surface"])
    CUTS.append((less.inputs[1], edge.inputs[1]))
    return m


def light(name, colour, strength, rim=False, attribute=False):
    """Glowing material. With `rim` only the edges glow, like glass in an X-ray."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, links = m.node_tree.nodes, m.node_tree.links
    n.remove(n["Principled BSDF"])
    e = n.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*colour, 1)
    e.inputs["Strength"].default_value = strength
    out = n["Material Output"]
    if attribute:
        a = n.new("ShaderNodeAttribute")
        a.attribute_name = "glow"
        links.new(a.outputs["Color"], e.inputs["Color"])
    if rim:
        w = n.new("ShaderNodeLayerWeight")
        w.inputs["Blend"].default_value = 0.35
        q = n.new("ShaderNodeMath")
        q.operation = "MULTIPLY"
        q.inputs[1].default_value = strength
        links.new(w.outputs["Facing"], q.inputs[0])
        t = n.new("ShaderNodeBsdfTransparent")
        s = n.new("ShaderNodeAddShader")
        links.new(q.outputs[0], e.inputs["Strength"])
        links.new(e.outputs[0], s.inputs[0])
        links.new(t.outputs[0], s.inputs[1])
        links.new(s.outputs[0], out.inputs["Surface"])
        m.surface_render_method = "BLENDED"
        GHOST.append(q.inputs[1])
    else:
        links.new(e.outputs[0], out.inputs["Surface"])
    return m


CUTS, GHOST = [], []
M = {
    0: material("paint", (0.50, 0.012, 0.010), 0.25, 0.30, 1.0),
    1: material("chrome", (0.72, 0.75, 0.78), 1, 0.10),
    2: material("black", (0.016, 0.019, 0.023), 0.2, 0.38, 0.3, bump=0.12),
    3: material("rubber", (0.010, 0.010, 0.011), 0, 0.72),
    4: material("dark", (0.03, 0.038, 0.045), 0.8, 0.30),
    7: material("hot", (0.50, 0.17, 0.06), 1, 0.27, 0, 0.34, cuts=False),
    8: material("copper", (0.85, 0.36, 0.16), 1, 0.25),
    9: material("cast", (0.36, 0.39, 0.42), 0.9, 0.42, 0, 0, 0.35),
}
INNER = {
    1: material("steel", (0.74, 0.77, 0.80), 1, 0.16, cuts=False),
    9: material("forged", (0.46, 0.49, 0.53), 1, 0.34, cuts=False),
}
XRAY, GAS, CELL = (
    light("xray", (0.05, 0.48, 0.78), 0.3, True),
    light("gas", (1, 1, 1), 6, attribute=True),
    light("cell", (1, 1, 1), 1.5, attribute=True),
)
FIRE = light("fire", (1, 0.26, 0.03), 9)
t = CELL.node_tree
n, links = t.nodes, t.links
e = next(x for x in n if x.type == "EMISSION")
a = next(x for x in n if x.type == "ATTRIBUTE")
b = n.new("ShaderNodeBsdfPrincipled")
q = n.new("ShaderNodeAddShader")
e.inputs["Strength"].default_value = 0.9
b.inputs["Roughness"].default_value = 0.45
links.new(a.outputs["Color"], b.inputs["Base Color"])
links.new(b.outputs[0], q.inputs[0])
links.new(e.outputs[0], q.inputs[1])
links.new(q.outputs[0], n["Material Output"].inputs["Surface"])


def thing(name, v, mats=None, parent=None):
    """Triangles from build_engine -> one Blender object."""
    p, inv = np.unique(np.round(swap(v[:, :3]), 5), axis=0, return_inverse=True)
    f = inv.reshape(-1, 3)
    k = v[::3, 6].astype(int)
    good = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    f, k = f[good], k[good]
    me = bpy.data.meshes.new(name)
    me.from_pydata(p.tolist(), [], f.tolist())
    used = sorted(set(k.tolist()))
    for u in used:
        me.materials.append(mats.get(u, M[u]) if isinstance(mats, dict) else mats or M[u])
    me.polygons.foreach_set("material_index", [used.index(i) for i in k])
    me.update()
    o = bpy.data.objects.new(name, me)
    S.collection.objects.link(o)
    import bmesh

    b = bmesh.new()
    b.from_mesh(me)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    b.to_mesh(me)
    b.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(38))
    return o


# ---------- the engine: each part knows where it flies in from
PARTS = []
for i, v in enumerate(E.body()):
    c = (v[:, :3].min(0) + v[:, :3].max(0)) / 2
    big = np.ptp(v[:, :3], axis=0).max()
    hot = v[0, 6] == 7
    far = np.array(
        [
            c[0] * 0.55,
            (c[1] - 1.5) * 1.25 + (0.5 if c[1] > 2.5 else 0),
            c[2] * 2.3 + (0.5 if c[2] > 0.5 else -0.5 if c[2] < -0.5 else 0),
        ]
    ) * (1 if big > 0.5 else 1.12)
    PARTS.append((thing(f"part{i}", v), far, float(np.clip((c[1] - 0.1) / 4.4, 0, 1)), i, hot))
CANS = [i for o, _, _, i, hot in PARTS if o.location is not None and abs(o.bound_box[0][2] - 3.35) < 0.03]
GHOSTS = [thing(f"ghost{i}", v, XRAY) for i, v in enumerate(E.body()) if v[0, 6] != 7]
TURNING = [(thing("pulley", E.pulleys()), (2.07, E.CRANK_Y, 0), 1), (thing("fan", E.fan()), (2.24, 1.92, 0), 1.4)]
BELT = thing("belt", E.belt())
CRANK = thing("crank", E.crank(), INNER)
PIST, RODS = (
    [thing(f"piston{i}", E.piston(), INNER) for i in range(6)],
    [thing(f"rod{i}", E.rod(), INNER) for i in range(6)],
)
FLAMES = []
for x in E.CYL:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1)
    o = bpy.context.object
    o.data.materials.append(FIRE)
    FLAMES.append(o)
LAMPS = []
for x in E.CYL:
    d = bpy.data.lights.new("flash", "POINT")
    d.color = (1, 0.42, 0.10)
    d.shadow_soft_size = 0.1
    o = bpy.data.objects.new("flash", d)
    o.location = (x, 0, 2.16)
    S.collection.objects.link(o)
    LAMPS.append(o)

# ---------- the catalyst: a honeycomb inside the can
CAN = np.array([0, 3.78, 0.10])
HEX = []
size = 0.026
for q in range(-11, 12):
    for r in range(-11, 12):
        y, z = size * 1.732 * (q + r / 2), size * 1.5 * r
        if math.hypot(y, z) < 0.395:
            HEX.append((y, z))
HEX = np.array(HEX)
seed = np.random.default_rng(4)
BREAK, SPIN, WAY = seed.random(len(HEX)), seed.normal(size=(len(HEX), 3)), seed.normal(size=(len(HEX), 3))
BREAK += (HEX[:, 1] < -0.02) * 0.45 + (np.hypot(*HEX.T) < 0.06) * 0.5
CUTAWAY = (HEX[:, 1] > 0.06) & (HEX[:, 0] > -0.16)
LONG = np.linspace(-0.82, 0.74, 25)
P0, F0, ID0 = [], [], []
for i, (y, z) in enumerate(HEX):
    a = np.arange(6) * math.pi / 3 + math.pi / 6
    base = len(P0)
    for x in LONG:
        for s in (0.97, 0.80):
            for t in a:
                P0.append((x, y + size * s * math.cos(t), z + size * s * math.sin(t)))
                ID0.append(i)
    n = len(LONG)
    for j in range(n - 1):
        for k in range(6):
            for s, flip in ((0, 0), (6, 1)):
                u = [
                    base + j * 12 + s + k,
                    base + j * 12 + s + (k + 1) % 6,
                    base + (j + 1) * 12 + s + (k + 1) % 6,
                    base + (j + 1) * 12 + s + k,
                ]
                F0.append(u[::-1] if flip else u)
    for j in (0, n - 1):
        for k in range(6):
            F0.append(
                [base + j * 12 + k, base + j * 12 + (k + 1) % 6, base + j * 12 + 6 + (k + 1) % 6, base + j * 12 + 6 + k]
            )
P0, ID0 = np.array(P0), np.array(ID0)
me = bpy.data.meshes.new("comb")
me.from_pydata(swap(P0 + CAN).tolist(), [], F0)
me.materials.append(CELL)
COMB = bpy.data.objects.new("comb", me)
S.collection.objects.link(COMB)
me.color_attributes.new("glow", "FLOAT_COLOR", "POINT")

# ---------- the gas: small bright grains on the real path of the pipe
ROUTE = np.array(
    [
        (-1.15, 2.12, 1.22),
        (-1.65, 2.12, 1.22),
        (-1.98, 2.25, 1.15),
        (-2.12, 2.75, 0.85),
        (-2.12, 3.35, 0.45),
        (-1.95, 3.70, 0.18),
        (-1.60, 3.78, 0.10),
        (-1.25, 3.78, 0.10),
        (-0.9, 3.78, 0.1),
        (-0.3, 3.78, 0.1),
        (0.3, 3.78, 0.1),
        (0.9, 3.78, 0.1),
        (1.3, 3.78, 0.10),
        (1.75, 3.78, 0.10),
        (2.15, 3.86, 0.10),
        (2.38, 4.22, 0.10),
        (2.42, 4.62, 0.10),
        (2.46, 5.4, 0.10),
        (2.7, 6.4, 0.1),
    ]
)


def along(u, pts=ROUTE):
    """Smooth position on the route, u from 0 to 1."""
    q = np.vstack([2 * pts[0] - pts[1], pts, 2 * pts[-1] - pts[-2]])
    w = np.clip(np.asarray(u, float), 0, 0.99999) * (len(pts) - 1)
    i = w.astype(int)
    t = (w - i)[..., None]
    a, b, c, d = q[i], q[i + 1], q[i + 2], q[i + 3]
    return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)


N = 5200
GU, GR, GA, GS = seed.random(N), np.sqrt(seed.random(N)), seed.random(N) * 6.283, seed.random(N)
OCT = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
OF = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
me = bpy.data.meshes.new("gas")
me.from_pydata(
    np.zeros((N * 6, 3)).tolist(), [], (np.array(OF)[None] + np.arange(N)[:, None, None] * 6).reshape(-1, 3).tolist()
)
me.materials.append(GAS)
GASO = bpy.data.objects.new("gas", me)
S.collection.objects.link(GASO)
me.color_attributes.new("glow", "FLOAT_COLOR", "POINT")


def gas(t, broken, bright, grain):
    u = (GU + t * 0.085 * (0.8 + 0.4 * GS)) % 1
    p = along(u)
    f = along(np.minimum(u + 0.002, 1)) - along(np.maximum(u - 0.002, 0))
    f /= np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-9)
    s = np.cross(f, (0.2, 0.1, 1.0))
    s /= np.linalg.norm(s, axis=1, keepdims=True)
    v = np.cross(f, s)
    x = p[:, 0]
    inside = (p[:, 1] > 3.7) & (x > -1.3) & (x < 1.25) & (p[:, 1] < 3.9)
    wide = (
        np.where(inside, np.interp(x, (-1.3, -1.03, 0.9, 1.2), (0.12, 0.37, 0.37, 0.11)), 0.115)
        + np.maximum(0, p[:, 1] - 4.6) * 0.28
    )
    ang = GA + u * 14 + t * 0.5
    p = p + (s * np.cos(ang)[:, None] + v * np.sin(ang)[:, None]) * (wide * GR)[:, None]
    after = np.clip((u - 0.52) / 0.10, 0, 1) * (GS > broken)
    c = np.where(after[:, None] > 0.5, (0.10, 0.75, 1.0), (1.0, 0.25, 0.03)) * (0.35 + 1.5 * GS[:, None] ** 3) * bright
    GASO.data.vertices.foreach_set(
        "co",
        swap(
            (
                p[:, None] + OCT[None] * (grain * (0.5 + GS))[:, None, None]
                if np.ndim(grain)
                else p[:, None] + OCT[None] * grain * (0.5 + GS)[:, None, None]
            ).reshape(-1, 3)
        ).ravel(),
    )
    GASO.data.attributes["glow"].data.foreach_set("color", np.repeat(np.hstack([c, np.ones((N, 1))]), 6, 0).ravel())
    GASO.data.update()


def comb(t, wave, broken, power):
    """`wave` runs through the honeycomb and shows where NOx is being removed. `broken` is the share of dead channels."""
    k = np.clip((broken * 1.5 - BREAK) / 0.10, 0, 1)[ID0]
    turn = SPIN[ID0] * k[:, None] * np.array([0.5, 0.05, 0.05])
    mid = np.column_stack([np.zeros(len(ID0)), HEX[ID0]])
    q = P0 - mid
    q = q + np.cross(turn, q) * 0.6
    off = WAY[ID0] * k[:, None] * np.array([0.07, 0.014, 0.014])
    where = q + mid + off + CAN
    if t >= C:
        where[CUTAWAY[ID0]] = (0, -50, 0)
    COMB.data.vertices.foreach_set("co", swap(where).ravel().astype(np.float32))
    d = (P0[:, 0] + 0.82) / 1.56
    heat = np.exp(-(((d - wave) / 0.16) ** 2))[:, None]
    base = (
        np.array((0.03, 0.42, 0.66))[None] * np.clip(wave - d + 0.1, 0, 1)[:, None] * 0.5
        + np.array((0.85, 0.20, 0.04)) * np.clip(d - wave + 0.1, 0, 1)[:, None] * 0.16
        + np.array((0.30, 0.95, 1.0)) * heat * 1.1
    )
    pulse = 0.45 + 0.55 * np.sin(P0[:, 0] * 26 - t * 9)[:, None] ** 2
    base = base * pulse * (1 - k[:, None]) + np.array((0.55, 0.02, 0.01)) * k[:, None] * 0.9
    COMB.data.attributes["glow"].data.foreach_set(
        "color", np.hstack([base * power, np.ones((len(base), 1))]).ravel().astype(np.float32)
    )
    COMB.data.update()


# ---------- studio
w = bpy.data.worlds.new("night")
S.world = w
w.use_nodes = True
bg = w.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.006, 0.016, 0.024, 1)
bg.inputs[1].default_value = 0.6


def area(at, to, size, colour, watts):
    d = bpy.data.lights.new("area", "AREA")
    d.shape = "RECTANGLE"
    d.size, d.size_y = size
    d.color, d.energy = colour, watts
    o = bpy.data.objects.new("area", d)
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    S.collection.objects.link(o)
    return o


LIT = [
    area((0, -5, 7.5), (0, 0, 1.6), (8, 1.1), (1, 0.97, 0.92), 1500),
    area((-7, -2, 3.2), (0, 0, 2), (1.0, 5), (1, 0.42, 0.16), 900),
    area((6, 4.5, 4.6), (0, 0, 2), (1.0, 6), (0.16, 0.72, 1), 900),
    area((1, 6, 5.5), (0, 0, 2.2), (7, 0.8), (0.5, 0.85, 1), 1100),
    area((0.5, -8.5, 2.6), (0, 0, 2), (9, 3.2), (0.85, 0.93, 1), 520),
]
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
FLOOR = bpy.context.object
fm = bpy.data.materials.new("floor")
fm.use_nodes = True
b = fm.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.006, 0.012, 0.016, 1)
b.inputs["Roughness"].default_value = 0.45
b.inputs["Specular IOR Level"].default_value = 0.12
FLOOR.data.materials.append(fm)
cam = bpy.data.cameras.new("cam")
CAM = bpy.data.objects.new("cam", cam)
S.collection.objects.link(CAM)
S.camera = CAM
cam.clip_start = 0.004
cam.dof.use_dof = True
cam.sensor_width = 36
BODYLIGHT = bpy.data.lights.new("torch", "POINT")
BODYLIGHT.color = (1, 0.5, 0.2)
TORCH = bpy.data.objects.new("torch", BODYLIGHT)
S.collection.objects.link(TORCH)


def aim(eye, at, lens, stop=5.6, roll=0, focus=None):
    e, a = Vector(swap(np.asarray(eye, float))), Vector(swap(np.asarray(at, float)))
    q = (a - e).to_track_quat("-Z", "Y")
    CAM.matrix_world = Matrix.Translation(e) @ q.to_matrix().to_4x4() @ Matrix.Rotation(roll, 4, "Z")
    cam.lens = lens
    cam.dof.aperture_fstop = stop
    cam.dof.focus_distance = focus or (a - e).length


def put(o, x, y, z, rx=0):
    o.matrix_world = Matrix.Translation((x, -z, y)) @ Matrix.Rotation(rx, 4, "X")


def state(t):
    """Set the whole scene for second t."""
    s = 0 if t < A else 1 if t < B else 2 if t < C else 3
    # assembly: low parts first, then up
    for o, far, high, i, hot in PARTS:
        k = (
            1 - sm(t, 0.9 + high * 2.9 + (i * 0.618 % 1) * 0.35, 2.9 + high * 2.9 + (i * 0.618 % 1) * 0.35)
            if s == 0
            else 0
        )
        spin = k * 0.5 * ((i * 0.37 % 1) - 0.5)
        o.matrix_world = Matrix.Translation(Vector((far[0], -far[2], far[1])) * k) @ Matrix.Rotation(spin, 4, "Z")
        o.hide_render = (s == 2 and not (hot or i in CANS)) or (s == 3 and not hot)
    sweep = -99.0 if s == 0 else mix(-2.7, 2.9, sm(t, A + 0.3, A + 2.5)).item() if s == 1 else 99.0
    for a, e in CUTS:
        a.default_value = sweep
        e.default_value = sweep
    if s in (2, 3):  # the hot pipe stays solid: it must not be cut
        for a, e in CUTS:
            a.default_value = -99
            e.default_value = -99
    GHOST[0].default_value = {0: 0, 1: 0.26, 2: 0, 3: 0.20}[s]
    for o in GHOSTS:
        o.hide_render = s in (0, 2)
    # the moving parts
    turn = 0 if t < 5.6 else (t - 5.6) ** 2 * 2.2 if t < 8 else 12.7 + (t - 8) * 10.5
    enter = 1 - sm(t, 0.4, 3.4) if s == 0 else 0
    for o, (x, y, z), k in TURNING:
        put(o, x + enter * 2.4, y, z, turn * k)
        o.hide_render = s == 2
    put(BELT, enter * 1.8, 0, 0)
    BELT.hide_render = s == 2
    put(CRANK, 0, E.CRANK_Y - enter * 0.9, 0, turn)
    CRANK.hide_render = s == 2
    for i, (x, throw, fire) in enumerate(zip(E.CYL, (0, 240, 120, 120, 240, 0), (0, 480, 240, 600, 120, 360))):
        a = turn + math.radians(throw)
        q = E.THROW * math.sin(a)
        pin = E.CRANK_Y + E.THROW * math.cos(a) + math.sqrt(E.ROD**2 - q * q)
        lift = enter * (2.2 + 0.25 * i)
        put(PIST[i], x, pin + lift, 0)
        put(RODS[i], x, pin + lift * 0.6, 0, -math.asin(q / E.ROD))
        PIST[i].hide_render = RODS[i].hide_render = s == 2
        f = (
            math.exp(-((turn - math.radians(fire)) % (4 * math.pi)) * 1.1)
            if s in (1, 3) and (s == 3 or x < sweep)
            else 0
        )
        FLAMES[i].hide_render = f < 0.04
        gap = max(0.02, 2.21 - pin - 0.20)
        FLAMES[i].matrix_world = Matrix.Translation((x, 0, 2.21 - gap / 2)) @ Matrix.Diagonal(
            (0.20 * f**0.3, 0.20 * f**0.3, gap / 2, 1)
        )
        LAMPS[i].data.energy = 26 * f
    # gas and honeycomb
    GASO.hide_render = s < 2 and t < A + 2.4
    COMB.hide_render = s < 2
    broken = sm(t, 23.2, 25.0) * 0.42 if s == 3 else 0
    if not GASO.hide_render:
        gas(t, 0.03 + broken * 1.3, {1: 1, 2: 1.2, 3: 1.4}[s], 0.0045 if s != 2 else 0.0016)
    if s >= 2:
        comb(t, 1.7 if s == 3 else sm(t, B + 2.6, B + 6.4) * 1.75 - 0.5, broken, 1.0 if s == 2 else 0.9)
    FLOOR.hide_render = s == 2
    for o in LIT:
        o.hide_render = s == 2
    for o, on in zip(LIT, (1500, 900, 900, 1100, 520)):
        o.data.energy = on * (sm(t, 0, 1.6) if s == 0 else (0.55 - 0.25 * sm(t, A, A + 2)) if s == 1 else 0.30)
    if s == 3:
        LIT[2].hide_render = True  # its reflection would lie on the floor beside the engine
    BODYLIGHT.energy = 0
    M[7].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.05 if s == 2 else 0.34
    # camera
    if s == 0:
        k = sm(t, 0, A)
        g = -1.05 + 1.35 * k
        r = 12.6 - 3.9 * k
        at = mix((0, 2.7, 0), (0.05, 2.25, 0), k)
        aim(at + np.array([math.sin(g) * r, 0.9 - 0.2 * k + (1 - k) * 1.2, math.cos(g) * r]), at, 34 + 4 * k, 8)
    elif s == 1:
        k = (t - A) / (B - A)
        e = sm(t, A, B)
        at = mix((-1.0, 1.95, 0), (0.75, 1.75, 0), e)
        aim(at + np.array([-1.6 + 3.0 * k, 0.75 - 0.5 * e, 5.6 - 1.5 * math.sin(k * 3.1)]), at, 36, 4)
    elif s == 2:
        u = mix(0.015, 0.438, sm(t, B, B + 4.4) * 0.55 + 0.45 * min(1, max(0, (t - B) / 5.2))).item()
        e = along(np.array([u]))[0]
        a = along(np.array([min(1, u + 0.035)]))[0]
        k = sm(t, B + 4.0, B + 5.6)
        aim(mix(e, (-1.40, 3.86, 0.16), k * 0.0), a, 15 + 3 * k, 11, (t - B) * 0.16, 0.25)
        BODYLIGHT.energy = 0.9
        TORCH.location = swap(mix(e, a, 0.3))
    else:
        k = sm(t, C, D)
        g = mix(0.62, -0.30, k).item()
        r = mix(2.9, 8.6, sm(t, C + 2.8, D)).item()
        at = mix((-0.05, 3.74, 0.1), (0.1, 2.35, 0), sm(t, C + 2.8, D))
        aim(at + np.array([math.sin(g) * r, 0.25 + 0.35 * k, math.cos(g) * r]), at, 38, 5)


S.render.engine = "BLENDER_EEVEE"
e = S.eevee
for k, v in dict(taa_render_samples=40, use_raytracing=True, use_shadows=True).items():
    setattr(e, k, v)
S.view_settings.view_transform = "AgX"
S.view_settings.look = "AgX - Punchy"
S.render.image_settings.file_format = "PNG"
S.render.resolution_x, S.render.resolution_y = 1920, 1080
S.render.use_motion_blur = False

if __name__ == "__main__":
    out, first, last, step, percent = (sys.argv[sys.argv.index("--") + 1 :] + ["100"])[:5]
    S.render.resolution_percentage = int(percent)
    for f in range(int(first), int(last), int(step)):
        path = Path(out) / f"{f:04d}.png"
        if path.exists():
            continue
        state(f / FPS)
        S.render.filepath = str(path.resolve())
        bpy.ops.render.render(write_still=True)
