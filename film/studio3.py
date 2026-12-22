"""NOxPrint 3.0. Render the inspection atlas and a camera move through the inline six.
blender -b -t 6 -P film/studio3.py -- atlas    (also supports orbit, reel and rig)
"""

from pathlib import Path
import sys
import math
import bpy
import numpy as np
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "film"))
import engine_film as e  # noqa: E402

s = e.S
mode = sys.argv[sys.argv.index("--") + 1]
media = root / "src/noxprint/atlas"
media.mkdir(exist_ok=True)
renders = root / "build/studio3"
renders.mkdir(parents=True, exist_ok=True)
s.render.resolution_percentage = 100
s.render.resolution_x, s.render.resolution_y = 1440, 900
s.eevee.taa_render_samples = 20
s.eevee.use_raytracing = False
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_mode = "RGB"
s.render.fps = 24
s.render.use_persistent_data = True
e.cam.dof.use_dof = False
# Dark enamel, titanium and copper. Two long flags draw out the machined edges.
paint = e.M[0].node_tree.nodes["Principled BSDF"]
paint.inputs["Base Color"].default_value = (0.016, 0.23, 0.27, 1)
paint.inputs["Metallic"].default_value = 0.58
paint.inputs["Roughness"].default_value = 0.26
e.bg.inputs[0].default_value = (0.012, 0.032, 0.062, 1)
e.bg.inputs[1].default_value = 0.64
e.area((-4, 1, 7), (0, 0, 2), (5, 0.5), (0.16, 0.91, 1), 950)
e.area((4, -3, 2), (0, 0, 1.6), (0.35, 4), (0.85, 0.92, 1), 260)
e.area((-1, 0, 9), (0, 0, 0), (1.6, 7), (0.68, 0.83, 1), 420)
e.cam.lens = 52


def engine(angle, rise=2.0, scale=1, spread=0, time=6.8):
    e.state(time)
    for o, far, _, i, hot in e.PARTS:
        o.location = Vector((far[0], -far[2], far[1])) * spread
    for o, (x, y, z), _ in e.TURNING:
        o.location.x = x + 1.25 * spread
    e.BELT.location.x = spread * 0.7
    center = np.array([0, 2.22 + spread * 0.55, 0.14])
    e.aim(center + np.array([math.sin(angle) * 11.65, rise, math.cos(angle) * 11.65]) * scale, center, 50)
    e.M[7].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.12


def shot(kind, t=0.45):
    if kind == "engine":
        engine(0.68 - 0.65 * (t - 0.5), 2.6, 1.13)
    elif kind == "assembly":
        engine(-0.58 + t * 0.66, 3.8, 1.61, 0.49)
    elif kind == "cutaway":
        e.state(8.52 + t * 0.45)
        e.aim((2.15 - t * 2, 2.7, 6.1), (0.08, 1.65, 0.07), 42)
    elif kind == "comb":
        e.state(20 + t * 1.3)
        e.aim((1.9 - t, 4.58, 2.86), (-0.02, 3.78, 0.1), 48)
    elif kind == "flow":
        e.state(21 + t * 0.9)
        e.aim((0.8 + t * 2, 5.2, 6.25), (0, 3.55, 0.06), 49)
    elif kind == "crank":
        e.state(10 + t * 1.5)
        for ob in e.GHOSTS:
            ob.hide_render = True
        e.GASO.hide_render = True
        e.aim((-2.7 + t * 1.9, 2.55, 5.5), (0, 1.56, 0), 43)
    elif kind == "chamber":
        e.state(18.8 + 0.2 * t)
        e.aim((-0.18, 3.85, 0.135), (0.30, 3.79, 0.08), 20)
    elif kind == "sensor":
        engine(-0.1, 1.5, 1)
        e.aim((2.25, 4.85, 2.9), (1.34, 3.92, 0.1), 48)


def write(file):
    s.render.filepath = str(file)
    bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=True)


if mode == "atlas":
    for name in ("engine", "comb", "assembly", "cutaway", "flow", "crank", "sensor", "chamber"):
        shot(name)
        write(media / (name + ".png"))
elif mode == "orbit":
    s.eevee.taa_render_samples = 6
    s.render.resolution_x, s.render.resolution_y = 896, 560
    s.render.image_settings.file_format = "JPEG"
    s.render.image_settings.quality = 94
    for i in range(36):
        engine(0.68 + math.tau * i / 36, 2.65, 1.17)
        write(media / f"spin{i:02}.jpg")
    for i in range(21):
        p = i / 20
        engine(0.68 - 0.96 * p, 2.65 + p, 1.17 + 0.5 * p, 0.52 * p)
        write(media / f"lift{i:02}.jpg")
elif mode == "reel":
    s.render.resolution_x, s.render.resolution_y = 1280, 800
    s.eevee.taa_render_samples = 6
    s.render.image_settings.file_format = "JPEG"
    s.render.image_settings.quality = 96
    for frame in range(216):
        section, i = divmod(frame, 36)
        t = i / 35
        p = t * t * (3 - 2 * t)
        if section == 0:
            engine(-0.66 + 1.34 * p, 3.8 - p, 1.75 - 0.60 * p, 0.58 * (1 - p), 6.0 + 1.1 * t)
        elif section == 1:
            shot("cutaway", t)
        elif section == 2:
            shot("crank", t)
        elif section == 3:
            shot("flow", t)
        elif section == 4:
            shot("comb", t)
        else:
            engine(0.9 - 0.7 * p, 2.65, 1.18, 0, 6 + t * 0.95)
        write(renders / f"{frame:04}.jpg")
elif mode == "rig":
    s.frame_start = 1
    s.frame_end = 120
    for o, _, _, i, hot in e.PARTS:
        o.name = ("Exhaust" if hot else "Power unit") + f" | {i:03}"
    e.CAM.name = "Assembly orbit"
    for frame in range(1, 121):
        s.frame_set(frame)
        t = (frame - 1) / 119
        u = e.sm(t, 0, 0.74)
        engine(-0.95 + 1.77 * e.sm(t, 0, 1), 3.8 - 1.3 * u, 1.85 - 0.68 * u, 0.66 * (1 - u), 5.6 + t * 1.38)
        bpy.context.view_layer.update()
        for obj in [e.CAM, e.BELT, e.CRANK, *e.PIST, *e.RODS, *(o for o, _, _ in e.TURNING)]:
            for channel in ("location", "rotation_euler"):
                obj.keyframe_insert(data_path=channel)
        if frame in (1, 120) or frame % 4 == 0:
            for obj, *_ in e.PARTS:
                obj.keyframe_insert(data_path="location")
    s.frame_set(1)
    for obj in s.objects:
        obj.hide_set(obj.hide_render)
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_perspective = "CAMERA"
            area.spaces.active.overlay.show_overlays = False
    s.render.filepath = "//frames/"
    s.render.image_settings.file_format = "PNG"
    bpy.ops.wm.save_as_mainfile(filepath=str(renders / "NOxPrint-Assembly.blend"), compress=True)
