"""Second exam for short trips, with a version frozen on 24 December. Rules: docs/SHORT_TRIPS_RULE.md
python experiments/short_trips.py seen | exam"""

import sys
from pathlib import Path

import joblib
import pandas as pd

sys.path[:0] = ["src", "experiments"]
import expected_nox as N  # noqa: E402

SHORT = "C, today's features"
CACHE = Path("data/cache")


def alarms(s, name, line, kind="healthy", size=0.0):
    """One row for each recording: did any of its checks raise an alarm?"""
    s = s[(s.kind == kind) & (s["size"] == size)]
    return (s[name] > line).groupby(s.file).max()


def rules(long, short, total, lines):
    a, c = alarms(long, "A", lines["A"]), alarms(short, SHORT, lines[SHORT])
    ten = alarms(short, SHORT, lines[SHORT], "less NOx removed", 10.0)
    share = (len(a) + len(c)) / total
    return [
        ("P1", share >= 0.75, f"judged {share:.0%} of {total} recordings, by A alone {len(a) / total:.0%}"),
        ("P2", c.mean() <= a.mean(), f"unchanged, with an alarm: short {c.sum()} of {len(c)}, A {a.sum()} of {len(a)}"),
        ("P3", ten.mean() >= 0.7, f"10-point loss, with an alarm: {ten.sum()} of {len(ten)}"),
    ]


def scored(trips, frozen):
    judged = {t["file"] for t in trips if t["cases"] and N.by_long(t)}
    out = []
    for name, n in (("A", N.LONG), (SHORT, N.SHORT)):
        use = [t for t in trips if t["cases"] and (t["file"] in judged) == (name == "A")]
        made = [x[~x.extra] for t in use for x in N.rows(t, frozen[name]["expected"], n)]
        F = pd.concat(made, ignore_index=True)
        out.append(F.assign(**{name: N.score(frozen[name]["models"], F[N.features(name)])}))
    return out


def main(step):
    sys.modules["__main__"].Expected = N.Expected  # the frozen file was written by expected_nox.py run as a program
    frozen = joblib.load(CACHE / "expected_frozen.pkl")
    lines = {k: frozen[k]["limit"] for k in ("A", SHORT)}
    if step == "exam":
        N.build(("unseen",), "short_trips_exam.pkl")
    trips = joblib.load(CACHE / ("short_trips_exam.pkl" if step == "exam" else "expected_exam.pkl"))
    long, short = scored(trips, frozen)
    text = "\n".join(
        [
            f"{'Exam, opened once' if step == 'exam' else 'Seen data'}: {len(trips)} recordings. All faults are simulated."
        ]
        + [f"{k} {'PASS' if ok else 'FAIL'}  {why}" for k, ok, why in rules(long, short, len(trips), lines)]
        + ["", "Not rules. Recordings judged as usual", N.summary(long, {"A": lines["A"]}).to_string()]
        + ["", "Short recordings", N.summary(short, {SHORT: lines[SHORT]}).to_string()]
        + ["", "Short recordings by engine family", short.groupby("family").file.nunique().to_string()]
    )
    if step == "exam":
        text = "\n".join(x.rstrip() for x in text.splitlines())
        Path("experiments/short_trips.txt").write_text(text + "\n", encoding="utf8")
    print(text)


if __name__ == "__main__":
    main(sys.argv[1])
