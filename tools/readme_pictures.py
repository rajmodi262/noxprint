"""Draw the README pictures. Every number is copied from the document named beside it."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/pictures"
BACK, CARD, LINE = "#141217", "#1D1A20", "#37323D"
WHITE, SOFT, GOLD, CORAL = "#F6F3EC", "#B4AEBB", "#F3BF4C", "#FF6A45"
FONT = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif"


def words(x, y, text, size=18, colour=WHITE, weight=400, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{colour}" '
        f'font-weight="{weight}" text-anchor="{anchor}">{text}</text>'
    )


def save(name, height, label, parts):
    (OUT / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {height}" role="img" '
        f'aria-label="{label}" font-family="{FONT}">\n'
        f'<rect width="1200" height="{height}" rx="18" fill="{CARD}"/>\n' + "\n".join(parts) + "\n</svg>\n",
        encoding="utf-8",
        newline="\n",
    )


def faults():
    """README, original 1.3 benchmark: share of checks flagged, NOxPrint and one fixed limit."""
    rows = [
        ("Nothing added", 1, 2),
        ("Catalyst loses 5 points", 57, 6),
        ("Catalyst loses 10 points", 80, 22),
        ("Sensor drifts 10 ppm an hour", 84, 17),
        ("Sensor stuck", 97, 2),
    ]
    assert all(0 <= own <= 100 and 0 <= fixed <= 100 for _, own, fixed in rows)
    parts = [
        words(48, 62, "A fixed limit misses what an engine's own normal shows", 30, weight=700),
        words(48, 96, "Checks flagged out of 100. 61 truck engines the model had never seen, simulated faults.", 19, SOFT),
        f'<rect x="48" y="122" width="18" height="18" rx="4" fill="{GOLD}"/>',
        words(76, 137, "NOxPrint", 18),
        f'<rect x="184" y="122" width="18" height="18" rx="4" fill="{SOFT}"/>',
        words(212, 137, "One fixed limit for all engines", 18),
    ]
    for i, (name, own, fixed) in enumerate(rows):
        y = 172 + i * 76
        parts += [
            words(360, y + 34, name, 20, anchor="end"),
            f'<rect x="384" y="{y}" width="{own * 7}" height="26" rx="4" fill="{GOLD}"/>',
            words(396 + own * 7, y + 21, own, 22, weight=700),
            f'<rect x="384" y="{y + 30}" width="{fixed * 7}" height="18" rx="4" fill="{SOFT}"/>',
            words(396 + fixed * 7, y + 45, fixed, 17, SOFT),
        ]
    save("readme_faults.svg", 570, "NOxPrint flags 57 of 100 checks at a five point catalyst loss, a fixed limit 6", parts)


def sensor():
    """docs/NOX_SENSOR.md: mean error with the machine's own recent level, and with the software sensor."""
    parts = [
        words(48, 62, "A NOx sensor made of software: 22% less error, twice", 30, weight=700),
        words(48, 96, "Average error against the real analyser. Power plant gas turbines, hourly readings, 2024.", 19, SOFT),
    ]
    states = [("Oklahoma", "23 turbines, 83,781 hours", 6.47, 5.01), ("Texas", "73 turbines, 305,998 hours", 8.28, 6.45)]
    for i, (state, size, before, after) in enumerate(states):
        x = 48 + i * 570
        parts += [
            words(x, 156, state, 24, weight=700),
            words(x, 184, size, 18, SOFT),
            f'<rect x="{x}" y="208" width="{before * 45:.0f}" height="30" rx="4" fill="{SOFT}"/>',
            words(x + before * 45 + 12, 230, f"{before}%", 20, SOFT),
            f'<rect x="{x}" y="246" width="{after * 45:.0f}" height="42" rx="4" fill="{GOLD}"/>',
            words(x + after * 45 + 12, 276, f"{after}%", 28, weight=700),
        ]
    parts += [
        f'<rect x="48" y="322" width="18" height="18" rx="4" fill="{SOFT}"/>',
        words(76, 337, "The machine's own recent level", 18),
        f'<rect x="370" y="322" width="18" height="18" rx="4" fill="{GOLD}"/>',
        words(398, 337, "The software sensor", 18),
    ]
    save("readme_sensor.svg", 372, "Error falls from 6.47 to 5.01 percent in Oklahoma and 8.28 to 6.45 in Texas", parts)


def rules():
    """docs/ENGINE_TESTS.md (29), docs/EXPECTED_NOX.md (5 + 3), docs/NOX_SENSOR.md (3 + 4), docs/SAME_ROAD.md (6)."""
    groups = [
        ("Engines, ships and trucks", 20, 9),
        ("Software NOx sensor", 7, 0),
        ("Expected NOx and short trips", 5, 3),
        ("Same Road score", 2, 4),
    ]
    passed, failed = sum(g[1] for g in groups), sum(g[2] for g in groups)
    assert (passed, failed) == (34, 16)
    parts = [
        words(48, 62, f"{passed + failed} rules written before the results: {passed} passed, {failed} failed", 30, weight=700),
        words(48, 96, "Each mark is one rule. No rule was changed after its result.", 19, SOFT),
    ]
    for i, (name, good, bad) in enumerate(groups):
        y = 154 + i * 54
        parts.append(words(330, y + 6, name, 19, anchor="end"))
        for n in range(good + bad):
            x = 366 + n * 24
            if n < good:
                parts.append(f'<circle cx="{x}" cy="{y}" r="8.5" fill="{GOLD}"/>')
            else:
                parts.append(f'<circle cx="{x}" cy="{y}" r="7" fill="none" stroke="{CORAL}" stroke-width="3"/>')
        parts.append(words(366 + (good + bad) * 24 + 4, y + 6, f"{good} of {good + bad}", 19, SOFT))
    parts += [
        f'<circle cx="57" cy="376" r="8.5" fill="{GOLD}"/>',
        words(76, 382, "Passed", 18),
        f'<circle cx="169" cy="376" r="7" fill="none" stroke="{CORAL}" stroke-width="3"/>',
        words(188, 382, "Failed", 18),
    ]
    save("readme_rules.svg", 412, "34 of 50 rules passed and 16 failed", parts)


def flow():
    """How the parts are connected."""
    boxes = [
        (48, 152, "Public engine data", "trucks, ships, test benches", False),
        (440, 60, "PostgreSQL", "clean tables, 33 views", False),
        (832, 60, "Power BI", "8 + 17 pages", False),
        (440, 244, "Python", "learns the engine's normal", True),
        (832, 152, "Windows app", "alerts, review, reports", False),
        (832, 244, "Folder check", "many trips at once", False),
        (832, 336, "MATLAB", "728 values compared", False),
    ]
    parts = []
    for x1, y1, x2, y2 in [
        (368, 188, 440, 96), (368, 188, 440, 280), (760, 96, 832, 96),
        (760, 280, 832, 188), (760, 280, 832, 280), (760, 280, 832, 372),
    ]:  # fmt: skip
        parts.append(
            f'<path d="M{x1} {y1}C{x1 + 36} {y1} {x2 - 36} {y2} {x2} {y2}" fill="none" stroke="{GOLD}" stroke-width="2.5"/>'
        )
    for x, y, name, note, main in boxes:
        parts += [
            f'<rect x="{x}" y="{y}" width="320" height="72" rx="10" fill="{GOLD if main else LINE}"/>',
            words(x + 22, y + 31, name, 21, CARD if main else WHITE, 700),
            words(x + 22, y + 56, note, 17, CARD if main else SOFT),
        ]
    save("readme_flow.svg", 460, "Public data feeds PostgreSQL and Power BI, and Python with the app and MATLAB", parts)


def hero():
    """The rendered turntable from the app, with the title beside it."""
    face = "C:/Windows/Fonts/bahnschrift.ttf"
    big, line, small = (ImageFont.truetype(face, s) for s in (92, 34, 21))
    big.set_variation_by_name("Bold")
    # Fade the render into the background so that no picture edge shows.
    mask = Image.new("L", (896, 560))
    pixels = mask.load()
    for x in range(896):
        for y in range(560):
            near = min((x - 90) / 170, (895 - x) / 90, y / 50, (559 - y) / 70, 1)
            pixels[x, y] = int(255 * max(near, 0))
    frames = []
    for n in range(36):
        page = Image.new("RGB", (1200, 560), BACK)
        with Image.open(ROOT / f"src/noxprint/atlas/spin{n:02d}.jpg") as view:
            page.paste(view.convert("RGB"), (370, 0), mask)
        draw = ImageDraw.Draw(page)
        draw.text((56, 150), "NOxPrint", font=big, fill=GOLD)
        draw.text((60, 272), "Every diesel engine", font=line, fill=WHITE)
        draw.text((60, 314), "has its own normal.", font=line, fill=WHITE)
        draw.text((60, 386), "It learns that normal, flags a lasting", font=small, fill=SOFT)
        draw.text((60, 414), "change and says what to check first.", font=small, fill=SOFT)
        frames.append(page)
    frames[0].save(
        OUT / "readme_hero.webp", save_all=True, append_images=frames[1:], duration=130, loop=0, quality=72, method=4
    )


if __name__ == "__main__":
    faults()
    sensor()
    rules()
    flow()
    hero()
