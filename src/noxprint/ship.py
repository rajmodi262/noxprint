"""The ship engine room of the 3D window. Numbers: yearly medians of the navy training ship Gloria, from experiments/ship_for_app.py.
The model is an illustration, because the maker of the ship's engine is not known. It is built by film/ship_engine.py."""

import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE / "ship_data.json").read_text(encoding="utf-8"))
YEARS = list(DATA["gap"])
CYL, ANGLE = [-1.85 + 0.74 * i for i in range(6)], [math.radians(a) for a in (0, 240, 120, 120, 240, 0)]
CRANK_Y, SHAFT_Y, THROW, ROD = 1.22, 0.98, 0.25, 0.86  # the same sizes as in film/ship_engine.py
SCALE, SHIFT = 0.80, np.array([-1.5, 0, 0])
PAINT, HOT_PAINT, NONE = np.array([0.30, 0.68, 0.58]), np.array([0.80, 0.10, 0.04]), np.zeros(3)
WARM, COOL = np.array([2.4, 0.34, 0.08]), np.array([0.10, 0.80, 1.0])
SHELL = ("block", "doors", "sump", "sensors", "fuel", "airpipe", *(f"head{i}" for i in range(1, 7)))  # turns to glass
SMALL = (
    "sensors",
    "fuel",
    "gen_port",
    "gen_starboard",
    "air_bottles",
    "day_tank",
    "airpipe",
    "water_pump",
    "oil_pump",
    "exhaust",
)  # left out of the floor mirror, to stay fast
INSIDE = ("crank", "piston", "rod", "liner")
NAMES = {
    "filter": "Air filter",
    "turbo": "Turbocharger",
    "cooler": "Charge air cooler",
    "sea_pump": "Sea water pump",
    "water_pump": "Fresh water pump",
    "oil_filter": "Oil filters",
    "oil_cooler": "Oil cooler",
    "fuel": "Fuel pumps",
    "air_bottles": "Starting air bottles",
    "day_tank": "Daily fuel tank",
    "clutch": "Clutch",
    "gearbox": "Reduction gearbox",
    "servo": "Propeller pitch servo",
    "shaft": "Propeller shaft",
    "thrust": "Thrust bearing",
    "bearing1": "Support bearing 1",
    "bearing2": "Support bearing 2",
    "panel": "Control panel",
    "gen_port": "Port generator",
    "gen_starboard": "Starboard generator",
    **{f"head{i}": f"Cylinder {i}" for i in range(1, 7)},
}
AWAY = {
    "filter": (-0.8, 0.2, 1.5),
    "turbo": (-0.7, 0.9, 0),
    "cooler": (-1.2, 0, 0.4),
    "sea_pump": (-0.6, -0.1, 1.4),
    "water_pump": (-1.0, 0.1, 1.0),
    "oil_filter": (-0.4, 0, 0.9),
    "oil_cooler": (0, 0, 1.2),
    "fuel": (0, 0.1, 0.8),
    "air_bottles": (0, 2.3, 0),
    "day_tank": (0, 2.1, 0),
    "clutch": (0, 1.0, 0.5),
    "gearbox": (0, 0, 1.3),
    "servo": (0, 0.7, 0),
    "shaft": (0, 0, 0.9),
    "thrust": (0, 0.6, 0.5),
    "bearing1": (0, 0.8, 0.5),
    "bearing2": (0, 0.8, 0.5),
    "gen_port": (0, 1.5, 0),
    "gen_starboard": (0, 1.5, 0),
    "exhaust": (0, 1.2, -0.4),
    "sensors": (0, 1.2, 0),
    "airpipe": (0, 0.2, -0.9),
    "propeller": (0.6, 0, 0),
    **{f"head{i}": (0, 0.7, 0) for i in range(1, 7)},
}


def gaps(year):
    """For each cylinder: degrees against the other five, and True if it moved 10 or more since the year before."""
    i = YEARS.index(year)
    now, old = DATA["gap"][year], DATA["gap"][YEARS[i - 1]] if i else None
    return [(v, bool(old) and abs(v - old[k]) >= 10) for k, v in enumerate(now)]


def tests():
    """Headline and text for the tests with real damage, fails included. None of them ran on this ship."""
    t = DATA["tests"]
    found, named, runs, false = t["first"]
    hit, steps, wrong, other = t["injector"]
    f2, s2, n2 = t["second"]
    told, right = t["shortlist"]
    return "Tests with real damage", "\n".join(
        (
            "These ran on two other marine engines, not on this ship. The rules were written first. Click a part for its tests.",
            f"First engine: {found} of {runs} damaged runs found, alarm on {false} of {runs} normal parts. Right part named in {named}: that rule failed.",
            f"Same engine, blocked injector: alarm on the right cylinder at {hit} of {steps} load steps. {wrong or 'No'} alarm on {other} other parts. Only two runs, and the cylinder was known.",
            f"Second engine: {f2} of {n2} damaged runs found. The right system was named in {s2} and the right fault in {t['second_fault']}. Both naming rules failed. Its files hold only short snapshots.",
            f'Not a new test: a later shortlist held the right fault in {right} of {told} answers, and said "cannot tell" {n2 - told} times.',
        )
    )


def story(part, year):
    """Headline and text for the chosen part, or for the whole engine."""
    if not part:
        old = DATA["gap"][YEARS[max(0, YEARS.index(year) - 1)]]
        moved = [f"{k + 1} ({v - old[k]:+d} °C)" for k, (v, m) in enumerate(gaps(year)) if m]
        news = (
            f"Red: cylinder{'s' if len(moved) > 1 else ''} {' and '.join([', '.join(moved[:-1]), moved[-1]] if len(moved) > 1 else moved)} moved since the year before."
            if moved
            else "No cylinder moved 10 °C or more since the year before."
            if year != YEARS[0]
            else "The first year of records."
        )
        return (
            f"A real ship engine in {year}",
            f"Each number shows how much hotter or cooler a cylinder runs than the other five, in °C. {news} It is a reason to look, not proof of a fault. Click a part to see its readings. The model is an illustration.",
        )
    lines = []
    for r in DATA["parts"].get(part, []):
        v = r["value"]
        lines.append(
            f"{r['words']} in {r['unit']}: {', '.join(f'{y}: {x:g}' for y, x in v.items())}. Usual range {r['usual']}."
        )
    if part.startswith("head"):
        lines.append(
            f"In {year} it ran {abs(gaps(year)[int(part[4:]) - 1][0])} °C {'hotter' if gaps(year)[int(part[4:]) - 1][0] >= 0 else 'cooler'} than the other five."
        )
    if not lines:
        lines.append("The ship's crew did not write down a reading for this part.")
    if part in DATA["bench"]:
        fault, found, runs, later = DATA["bench"][part]
        lines.append(
            f'Test on another marine engine, "{fault.lower()}": found in {found} of {runs} runs. A method made later from the same runs names it in {later} of {runs}. That is not a new test.'
        )
    if part == "fuel" or part.startswith("head"):
        hit, steps, _, _ = DATA["tests"]["injector"]
        lines.append(
            f'Test on another marine engine, "blocked injector": alarm on the right cylinder at {hit} of {steps} load steps, in two runs.'
        )
    if part in DATA["tests"]["parts"]:
        faults, found, named, runs = DATA["tests"]["parts"][part]
        lines.append(
            f'Test on a second marine engine, "{", ".join(faults).lower()}": found in {found} of {runs} runs, right system in {named}.'
            + (
                " But it gave the same name to {} of the {} other runs, so this name is weak.".format(
                    *DATA["tests"]["wear_wrong"]
                )
                if part.startswith("head")
                else ""
            )
        )
    return NAMES[part], "\n".join(lines)


class ShipRoom:
    """Mixed into World. `ship_year`, `ship_part` and `ship_apart` are set by the window."""

    ship_year, ship_part, ship_apart, ship_tests = YEARS[-1], "", False, False

    def load_ship(self, make):
        with np.load(HERE / "ship3d.npz") as m:
            self.ship, self.ship_at = {}, {}
            for n in (k for k in m.files if not k.endswith("_order")):
                v = m[n].copy()
                if n == "piston":
                    v[:, 7] = 1  # the pistons glow by their measured gap
                low, high = v[:, :3].min(0), v[:, :3].max(0)
                self.ship[n], self.ship_at[n] = make((v, m[n + "_order"])), (low + high) / 2
        self.ship_at["shaft"] = np.array([6.4, 0.98, 0])
        self.ship_at["turbo"] = np.array([-3.02, 3.56, 0])
        self.ship_out = {}

    def ship_step(self, to):
        """Slide each part out or back. `to` moves a number towards its goal at a set speed."""
        for n in AWAY:
            self.ship_out[n] = to(self.ship_out.get(n, 0.0), float(self.ship_apart or n == self.ship_part), 1.5)

    def ship_place(self, n):
        """Where a part is now, in the world."""
        k = self.ship_out.get(n, 0.0)
        return (self.ship_at[n] + np.array(AWAY.get(n, (0, 0, 0))) * k * k * (3 - 2 * k) + SHIFT) * SCALE

    def ship_view(self, wave):
        if self.ship_part and not self.ship_apart:
            p = (self.ship_at[self.ship_part] + np.array(AWAY.get(self.ship_part, (0, 0, 0))) + SHIFT) * SCALE
            return p + (-1.6, 1.1, 6.6), p + (-0.5, 0.15, 0)
        return (
            ((-2.2 + wave(0.16) * 0.5, 4.2, 15.2), (0.45, 2.35, 0))
            if self.ship_apart
            else ((-2.4 + wave(0.16) * 0.5, 3.2, 13.6), (0.25, 2.0, 0))
        )

    def ship_near(self, x, y, reach):
        """The part under the mouse, or an empty text."""
        d, n = min(
            (math.hypot(a - x, b - y), n) for n in NAMES for a, b, w in (self.screen(self.ship_place(n)),) if w > 0
        )
        return n if d < reach else ""

    def ship_labels(self, tag):
        for i, (v, moved) in enumerate(gaps(self.ship_year)):
            n = f"head{i + 1}"
            tag(
                f"{v:+d}°" if v else "0°",
                self.ship_place(n) + (0, 0.72 if self.ship_apart else 0.62, 0),
                "hot" if moved else "",
                lambda n=n: self.ship_picked.emit(n),
            )
        x, y = (self.pointer + 1) / 2 * (self.width(), self.height())
        n = (
            self.ship_near(x, y, 60 * self.scale)
            if self.underMouse() and self.drag_from is None and not self.ship_part
            else ""
        )
        for k in {n, self.ship_part} - {""}:
            if not k.startswith("head"):
                tag(NAMES[k], self.ship_place(k) - (0, 0.62, 0), "on" if k == self.ship_part else "small")

    def draw_ship(self, vp, mirror):
        from .world import ease, place

        rise = (1 - ease(self.age(self.arrive) / 1.3)) * -3
        base = place(SHIFT * SCALE + (0, 0, rise), SCALE)
        sweep = -2.75 + self.xray * 5.6
        look = dict(lamp=1, ghost=0)
        state = gaps(self.ship_year)

        def draw(n):
            if mirror and n in SMALL:
                return
            k = self.ship_out.get(n, 0.0)
            out = np.array(AWAY.get(n, (0, 0, 0))) * k * k * (3 - 2 * k)
            spin = (
                place((0, SHAFT_Y, 0), 1, 0, 0, self.turn * 0.15) @ place((0, -SHAFT_Y, 0))
                if n == "propeller"
                else place()
            )
            self.put("solid", "Mo", base @ place(out) @ spin)  # the gearbox turns the propeller slower than the crank
            self.put(
                "solid",
                "paint",
                HOT_PAINT if n.startswith("head") and state[int(n[4:]) - 1][1] and not self.ship_tests else PAINT,
            )
            self.ship[n].draw()

        self.use("solid", vp, glow=NONE, paint=PAINT, sweep=sweep, side=0.0, **look)
        for n in self.ship:
            if n not in INSIDE and n not in SHELL:
                draw(n)
        if self.xray < 1:
            self.put("solid", "side", float(self.xray > 0))
            for n in SHELL:
                draw(n)
            self.put("solid", "side", 0.0)
        if not self.xray:
            return
        a0 = self.turn * 0.6
        self.put("solid", "Mo", base @ place((0, CRANK_Y, 0), 1, 0, 0, a0))
        self.put("solid", "side", -float(self.xray < 1))
        self.ship["crank"].draw()
        self.put("solid", "side", 0.0)
        for x, throw, (v, moved) in zip(CYL, ANGLE, state):
            if x > sweep:
                continue
            a = a0 + throw
            s = THROW * math.sin(a)
            pin = CRANK_Y + THROW * math.cos(a) + math.sqrt(ROD**2 - s * s)
            self.put(
                "solid",
                "glow",
                COOL * 0.22 if self.ship_tests else (WARM if moved else COOL) * (0.22 + min(abs(v), 30) / 30),
            )
            self.put("solid", "Mo", base @ place((x, pin, 0)))
            self.ship["piston"].draw()
            self.put("solid", "glow", NONE)
            self.put("solid", "Mo", base @ place((x, pin, 0), 1, 0, 0, -math.asin(s / ROD)))
            self.ship["rod"].draw()
        if mirror:
            return
        self.glass(True)
        self.put("solid", "ghost", 0.6)
        self.put("solid", "side", -float(self.xray < 1))
        for n in SHELL:
            draw(n)
        self.glass(False)
        self.put("solid", "ghost", 0)
        self.put("solid", "side", 0.0)
