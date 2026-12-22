"""Pictures and one file for a 3D printer, all from the real results. Run: python film/extras.py"""

import os
import sys
from concurrent.futures import ProcessPoolExecutor

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, "experiments")
sys.path.insert(0, "src")
from noxprint import analyse
from noxprint.world import print_mesh

NIGHT, ICE, RED, GREY, INK = "#08202c", "#cfeef4", "#ff5a38", "#b4c2d1", "#f2f6fa"
FOOT = """Two more have no bar, because they asked for a clear effect and found none: NOx did not rise clearly with mileage
in the recalled engines, and a truck's own past did not clearly improve the repair forecast."""
FAILED = [  # what was asked, what came out, both as share of 100
    ("First marine diesel\nname the fault", 62, 46, "6 of 13"),
    ("Ship, hourly rounds\nfind +25 °C", 80, 14, "14%"),
    ("Ship, sensors\nfind +25 °C", 80, 6, "6%"),
    ("Ship, recent normal\nfind +25 °C", 80, 38, "38%"),
    ("Second marine diesel\nname the system", 65, 55, "22 of 40"),
    ("Second marine diesel\nname the fault", 40, 27.5, "11 of 40"),
    ("Petrol engine\nquiet without a fault", 89, 16, "3 of 19"),
]


def lines(job):
    truck, files = job
    d = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    r = analyse.analyse(d, analyse.load_model())
    if r["status"] == "short":
        return None
    h = np.r_[r["normal_h"], r["now_h"]]
    t = np.r_[r["normal_ratio"], r["now_ratio"]] / max(r["normal_median"], 1e-6)
    hit = np.r_[np.zeros(len(r["normal_h"]), bool), np.isin(r["now_h"], r["flag_h"][r["flagged"]])]
    return truck, print_mesh(h, t, hit, 1500)[::2]


def font(n, bold=False):
    f = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", n)
    f.set_variation_by_name("Bold" if bold else "Regular")
    return f


def wall(cell=180, columns=11):
    from robustness import trips_by_truck

    with ProcessPoolExecutor(6) as pool:
        prints = [
            m
            for _, m in sorted((p for p in pool.map(lines, sorted(trips_by_truck().items())) if p), key=lambda p: p[0])
        ]
    k, rows, head = 2, -(-len(prints) // columns), 110  # drawn at double size, so that the edges get smooth
    im = Image.new("RGB", (cell * columns * k, (cell * 5 // 4 * rows + head) * k), NIGHT)
    d = ImageDraw.Draw(im)
    for i, m in enumerate(prints):
        x0, y0, s = (i % columns + 0.5) * cell * k, ((i // columns + 0.5) * cell * 5 / 4 + head) * k, cell * k / 5.4
        for x, y, w, bad in m[m[:, 6] > 0.0081][:, [0, 1, 6, 8]]:
            r = max(1.0, w * s)
            d.ellipse((x0 + x * s - r, y0 - y * s - r, x0 + x * s + r, y0 - y * s + r), fill=RED if bad > 0.5 else ICE)
    d.text((30 * k, 22 * k), f"{len(prints)} engines, {len(prints)} prints", INK, font(34 * k, True))
    d.text(
        (30 * k, 66 * k),
        "A wider ridge means more NOx than usual for that engine. Red is an alarm with no fault added.",
        GREY,
        font(18 * k),
    )
    im.resize((im.width // k, im.height // k), Image.LANCZOS).save("docs/pictures/wall_of_prints.png")


def failed():
    im = Image.new("RGB", (1500, 760), NIGHT)
    d, floor, tall = ImageDraw.Draw(im), 560, 3.9
    d.text((40, 28), "Nine of 29 rules failed. They were written before the results.", INK, font(36, True))
    d.text((40, 80), "Grey: what the rule asked for. Red: what came out.", GREY, font(20))
    for i, (name, asked, got, words) in enumerate(FAILED):
        x = 60 + i * 202
        d.rectangle((x, floor - asked * tall, x + 130, floor), fill="#1d3c4a")
        d.line((x, floor - asked * tall, x + 130, floor - asked * tall), fill=GREY, width=3)
        d.rectangle((x, floor - got * tall, x + 130, floor), fill=RED)
        d.text((x + 65, floor - asked * tall - 16), f"asked {asked}%", GREY, font(17), anchor="mm")
        d.text((x + 65, floor - got * tall + 16), words, "#2a0a00", font(21, True), anchor="mm")
        d.multiline_text((x + 65, floor + 36), name, INK, font(17), anchor="ma", align="center", spacing=5)
    d.multiline_text((40, 680), FOOT, INK, font(18), spacing=6)
    im.save("docs/pictures/failed_rules.png")


def solid(name="Engine B", mm=80, base=2.0, size=260):
    """A print as a plate with raised ridges, closed on all sides, so that a slicer accepts it."""
    d = pd.read_parquet(analyse.HOME / f"samples/{name}.parquet")
    r = analyse.analyse(d, analyse.load_model())
    h, v = np.r_[r["normal_h"], r["now_h"]], np.r_[r["normal_ratio"], r["now_ratio"]] / r["normal_median"]
    m = print_mesh(h, v, np.zeros(len(h), bool), 6000)[::2]
    half = 2.9
    step = 2 * half / (size - 1)
    z = np.full((size, size), base)
    for x, y, w in m[m[:, 6] > 0.0081][:, [0, 1, 6]]:
        i, j, k = (x + half) / step, (y + half) / step, int(w / step) + 2
        a, b = max(0, int(i) - k), max(0, int(j) - k)
        g = np.s_[b : int(j) + k + 1, a : int(i) + k + 1]
        yy, xx = np.mgrid[g[0].start : min(g[0].stop, size), g[1].start : min(g[1].stop, size)]
        ridge = base + 1.2 * np.clip(1.4 * (1 - np.hypot(xx - i, yy - j) * step / w), 0, 1)
        z[g] = np.maximum(z[g], ridge)
    at = np.linspace(0, mm, size)
    X, Y = np.meshgrid(at, at)
    top, low = np.dstack([X, Y, z]), np.dstack([X, Y, np.zeros_like(z)])

    def faces(p, flip=False):
        a, b, c, e = p[:-1, :-1], p[:-1, 1:], p[1:, 1:], p[1:, :-1]
        t = np.concatenate([np.stack([a, b, c], 2).reshape(-1, 3, 3), np.stack([a, c, e], 2).reshape(-1, 3, 3)])
        return t[:, ::-1] if flip else t

    def edge(f):
        return np.stack([f(low), f(top)])

    tri = np.concatenate([
        faces(top), faces(low, True),
        faces(edge(lambda p: p[0])), faces(edge(lambda p: p[-1]), True),
        faces(edge(lambda p: p[:, 0]), True), faces(edge(lambda p: p[:, -1])),
    ]).astype("<f4")  # fmt: skip
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    volume = float((tri[:, 0] * np.cross(tri[:, 1], tri[:, 2])).sum() / 6)
    assert base * mm * mm < volume < (base + 1.2) * mm * mm, "the solid is open or turned inside out"
    out = np.zeros(len(tri), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    out["n"], out["v"] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12), tri
    with open("film/engine_print.stl", "wb") as f:
        f.write(b"NOxPrint, print of one engine, millimetres".ljust(80) + np.uint32(len(tri)).tobytes() + out.tobytes())
    print(f"film/engine_print.stl: {mm} x {mm} x {z.max():.1f} mm, {len(tri):,} triangles, {volume / 1000:.0f} cm3")


if __name__ == "__main__":
    failed()
    solid()
    wall()
