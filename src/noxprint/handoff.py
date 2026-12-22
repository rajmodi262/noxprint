"""The same elapsed-time plot appears on screen and in the static engineering handoff."""

from html import escape as e

from .workflow import LIMITS, VERSION, current, utc

HEADING = "Diagnostic score  /  elapsed hours"
EXPLAIN = "Each dot ends one eligible check. Amber marks scores above the alert limit. Gaps are unscored."
PEER = "NOx at 250–300 °C compared with 146 engines (high above 0.5942 g/kg CO2)"


def plot(item):
    points = item["chart"]
    if not points:
        return ""
    first, last = points[0][0], points[-1][0]
    span = max(last - first, 1 / 60)
    limit = item["threshold"]
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="164" viewBox="0 0 800 164">',
        '<rect width="800" height="164" rx="9" fill="#101f31"/>',
        '<g font-family="Segoe UI" font-size="13" fill="#acc1d4">',
    ]
    for v in (0, 0.5, 1):
        y = 131 - 110 * v
        parts.append(f'<path d="M45 {y} H738" stroke="#30435a"/><text x="10" y="{y + 4}">{v:.1f}</text>')
    for i in range(6 if last > first else 1):
        parts.append(f'<text x="{33 + 138 * i}" y="154">{first + span * i / 5:.2f}</text>')
    y = 131 - 110 * limit
    parts.append(
        f'<path d="M45 {y} H738" stroke="#ffa942" stroke-dasharray="5 5"/>'
        f'<text x="748" y="{y + 4:.2f}" fill="#ffbb59">{limit:.3f}</text></g>'
    )
    previous = None
    for hour, score, flag in points:
        x, y = 45 + 690 * (hour - first) / span, 131 - 110 * score
        if previous and hour - previous[0] <= 1.001 / 60:
            parts.append(
                f'<path d="M{previous[1]:.2f} {previous[2]:.2f} L{x:.2f} {y:.2f}" stroke="#57cabc" stroke-width="2"/>'
            )
        color, size = ("#ffb442", 3) if flag else ("#57d6c1", 2)
        parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{size}" fill="{color}"/>')
        previous = (hour, x, y)
    return "".join(parts) + "</svg>"


def handoff(item):
    status = current(item)
    label = "DEMO  /  PUBLIC SAMPLES" if item["demo"] else "LOCAL RECORDING"
    events = "".join(
        f"<article><b>{e(event['state'])} · {e(event['time'])}</b><p>Reviewer {e(event['reviewer'])}"
        f" · Owner {e(event['owner'])} · {e(event.get('priority', 'Routine'))}</p><p>{e(event['note'])}</p>"
        f"<small>{e(event.get('attachment', ''))} {e(event.get('hash', ''))}</small></article>"
        for event in reversed(item["history"])
    )
    chart = plot(item)
    chart = f"<h2>{HEADING}</h2>{chart}<p>{EXPLAIN} The score is not a fault probability.</p>" if chart else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NOxPrint | {e(item["trip"])}</title>
<style>body{{font:16px/1.5 'Segoe UI',sans-serif;max-width:830px;margin:auto;padding:3vw;color:#183047;overflow-wrap:anywhere}}
header{{border-top:6px solid #087769;padding-top:16px;color:#08685d;font-weight:bold;letter-spacing:1px}}
h1{{margin:15px 0 4px}}h2{{font-size:18px;margin:20px 0 8px}}svg{{width:100%;height:auto}}
article,section{{background:#edf5f5;padding:14px 18px;border-left:4px solid #078377;margin:12px 0;break-inside:avoid}}
p{{white-space:pre-wrap;margin:6px 0}}small,footer{{color:#466077}}footer{{margin-top:26px;border-top:1px solid #cbd9dc;padding-top:14px}}
@media print{{body{{font-size:11pt;padding:0}}svg{{print-color-adjust:exact}}}}</style></head><body>
<header>NOxPrint {VERSION} &nbsp; / &nbsp; ENGINEERING HANDOFF &nbsp; / &nbsp; {label}</header>
<h1>{e(item["trip"])} · {e(item["title"])}</h1>
<p>{e(item["file"])} &nbsp; / &nbsp; {e(status["state"])} &nbsp; / &nbsp; Owner {e(status["owner"] or "unassigned")}</p>
<section><b>Suggested check</b><p>{e(item["action"])}</p></section>
<p>{e(item["detail"])}</p><p>{e(item["checks"])}</p>
<h2>Trip evidence</h2>
<p>Flagged checks &nbsp; {e(item["flags"])} · Peak score &nbsp; {item["peak"]} · Baseline NOx &nbsp; {item["baseline"]}</p>
<p>Next 30 minutes &nbsp; {item["forecast"]} · {item["interval"]}</p>
<p>{PEER} &nbsp; {item["peer"]}</p><p>{e(item["source"])}</p>
{chart}<h2>Review history · latest first</h2>{events or "<p>No review recorded.</p>"}
<h2>Reply requested</h2><p>Return the case ID, reviewer, UTC date, agreement or disagreement, evidence and next action to the owner.</p>
<footer>Case {item["id"]}<br>Analysed {item["analysed"]} · Exported {utc()}<br>{LIMITS}</footer></body></html>"""
