"""Joins the Blender pictures into one film with captions and a last card.
python film/cut_film.py <folder with 0000.png to 0647.png>"""

import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE, FOLDER, FPS, SECONDS, CARD = Path(__file__).resolve().parent, Path(sys.argv[1]), 24, 27, 6
missing = [i for i in range(FPS * SECONDS) if not (FOLDER / f"{i:04d}.png").exists()]
assert not missing, f"{len(missing)} pictures are missing, the first is {missing[0]}"
CAPTIONS = (
    (0.9, 6.3, "Every engine has its own normal."),
    (7.6, 12.6, "Burning fuel makes NOx, two harmful gases."),
    (13.5, 19.4, "The hot gas flows to the catalyst."),
    (20.3, 23.2, "It turns most NOx into nitrogen and water."),
    (23.6, 26.7, "When it wears out, more NOx gets through."),
)


def font(size, bold=False):
    f = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", size)
    f.set_variation_by_name("SemiBold" if bold else "Regular")
    return f


tmp = Path(tempfile.mkdtemp())
inputs = ["-framerate", str(FPS), "-i", str(FOLDER / "%04d.png")]
for i, (_, _, words) in enumerate(CAPTIONS):
    p = Image.new("RGBA", (1920, 1080))
    d = ImageDraw.Draw(p)
    for y in range(780, 1080):
        d.line(
            (0, y, 1920, y), fill=(0, 0, 0, int((y - 780) / 300 * 170))
        )  # keeps the words readable on bright pictures
    d.text((110, 925), words, font=font(58, True), fill="#f3f8fa")
    p.save(tmp / f"{i}.png")
    inputs += ["-loop", "1", "-framerate", str(FPS), "-t", str(SECONDS), "-i", str(tmp / f"{i}.png")]
p = Image.new("RGB", (1920, 1080), "#03070b")
d = ImageDraw.Draw(p)
d.text((110, 120), "Engines above the NOx limit", font=font(58, True), fill="#f3f8fa")
for y, number, colour, share, words in (
    (270, "57%", "#ff5a3c", 0.57, "of 54 engines from families recalled for worn catalysts"),
    (560, "2%", "#43d6e6", 0.02, "of 41 other engines tested in the same years"),
):
    d.text((104, y), number, font=font(190, True), fill=colour)
    d.text((560, y + 34), words, font=font(44), fill="#f3f8fa")
    d.rounded_rectangle((560, y + 112, 1800, y + 136), 12, fill="#16242d")
    d.rounded_rectangle((560, y + 112, 560 + 1240 * share, y + 136), 12, fill=colour)
d.text((110, 890), "NOxPrint", font=font(58, True), fill="#f3f8fa")
d.text(
    (110, 968),
    "Data: EPA road tests of truck engines, 2011 to 2015. The engine film is an illustration and shows no measured data.",
    font=font(30),
    fill="#9fb4c0",
)
p.save(tmp / "card.png")
inputs += ["-loop", "1", "-framerate", str(FPS), "-t", str(CARD), "-i", str(tmp / "card.png")]

# a soft glow on the bright parts, then the captions, then the card
g = [
    "[0]format=gbrp,split[a][b]",
    "[b]scale=480:270,lutrgb=r='max(val-120\\,0)*1.5':g='max(val-120\\,0)*1.5':b='max(val-120\\,0)*1.5',gblur=9,scale=1920:1080:flags=bicubic[glow]",
    "[a][glow]blend=all_mode=screen:all_opacity=0.45,fade=in:0:20[v0]",
]
for i, (a, b, _) in enumerate(CAPTIONS):
    g += [
        f"[{i + 1}]format=rgba,fade=in:st={a}:d=0.5:alpha=1,fade=out:st={b - 0.5}:d=0.5:alpha=1[c{i}]",
        f"[v{i}][c{i}]overlay=enable='between(t,{a},{b})'[v{i + 1}]",
    ]
n = len(CAPTIONS)
g += [
    f"[v{n}]format=yuv420p,settb=AVTB[film]",
    f"[{n + 1}]format=yuv420p,settb=AVTB[card]",
    f"[film][card]xfade=transition=fade:duration=0.7:offset={SECONDS - 0.7},fade=out:st={SECONDS + CARD - 1.4}:d=0.7[out]",
]
subprocess.run(
    [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        *inputs,
        "-filter_complex",
        ";".join(g),
        "-map",
        "[out]",
        "-r",
        str(FPS),
        "-c:v",
        "libx264",
        "-crf",
        "19",
        "-preset",
        "medium",
        "-movflags",
        "+faststart",
        str(HERE / "NOxPrint film.mp4"),
    ],
    check=True,
)
print("Saved", HERE / "NOxPrint film.mp4")
