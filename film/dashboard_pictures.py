"""Backgrounds for the Power BI pages, from the same 3D engine as the film. Run from the project folder: blender -b --factory-startup -P film/dashboard_pictures.py -- <folder> <percent> [names]
Writes smoke.png, xray.png and comb.png, and spots.json with the place of each engine part in the X-ray picture (0 to 1 from the left, 0 to 1 from the bottom)."""

import json, os, sys
from pathlib import Path

src = Path("film/engine_film.py").resolve()
exec(
    compile(
        src.read_text(encoding="utf8")
        .split('if __name__ == "__main__":')[0]
        .replace("Path(__file__)", f"Path(r'{src}')"),
        "film",
        "exec",
    )
)
from bpy_extras.object_utils import world_to_camera_view as seen

args = sys.argv[sys.argv.index("--") + 1 :]
out = Path(args[0]).resolve()
S.render.resolution_percentage = int(args[1])
want = args[2].split(",") if len(args) > 2 else ["smoke", "xray", "comb"]
cam.dof.use_dof = False


def save(name):
    LIT[2].hide_render = True  # it would leave a bright patch on the floor beside the engine
    S.render.filepath = str(out / f"{name}.png")
    bpy.ops.render.render(write_still=True)


def at(p):
    q = seen(S, CAM, Vector(swap(np.asarray(p, float))))
    return [round(q.x, 4), round(q.y, 4)]


PARTS_AT = {
    "Catalyst": (0.35, 3.74, 0.4),
    "Particle filter": (-0.55, 3.74, 0.4),
    "NOx sensor": (1.45, 4.0, 0),
    "Urea system": (-1.35, 3.95, 0),
    "EGR": (1.2, 2.35, 0.9),
    "Coolant": (2.3, 1.75, 0.2),
    "Fuel": (0.55, 0.85, 0.9),
    "Electrical supply": (-1.35, 1.45, 0.9),
    "Data link": (-0.2, 1.75, 0.9),
}
spots = {}
if "smoke" in want:  # engine low on the left, tailpipe open to the dark right side
    state(6.99)
    aim((3.4, 3.6, 13.5), (3.4, 3.35, 0), 34)
    save("smoke")
    spots["tailpipe"] = at(ROUTE[-1])
if "xray" in want:
    state(10.45)
    aim((2.3, 2.6, 11.4), (2.3, 2.35, 0), 40)
    save("xray")
    spots.update({k: at(p) for k, p in PARTS_AT.items()})
if "comb" in want:
    state(17.6)
    save("comb")
(out / "spots.json").write_text(json.dumps(spots, indent=1))
print(spots)
