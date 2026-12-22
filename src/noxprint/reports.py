"""Offline shift reports, printable summaries and reusable background export rules."""

from datetime import datetime, timezone
from html import escape as esc
from io import BytesIO
from pathlib import Path
import json
import uuid

from . import workflow as wf
from .handoff import handoff, plot

DE = {
    "Pattern": "Auffälliges Muster",
    "High NOx": "Erhöhter NOx-Wert",
    "No alert": "Kein Alarm",
    "Data issue": "Daten prüfen",
    "Open": "Offen",
    "Investigating": "In Prüfung",
    "Awaiting peer": "Rückmeldung ausstehend",
    "Action approved": "Maßnahme freigegeben",
    "Verification pending": "Verifizierung ausstehend",
    "Resolved": "Abgeschlossen",
    "Reopened": "Wieder geöffnet",
    "Reviewed": "Geprüft",
    "Routine": "Normal",
    "High": "Hoch",
    "Urgent": "Dringend",
    "less NOx removed": "Verringerte NOx-Umsetzung",
    "sensor drift": "Sensordrift",
    "sensor stuck": "Konstanter Sensorwert",
}
DE_ACTION = {
    "less NOx removed": "Last und Strecke vergleichen. Dosierung und Qualität des Reduktionsmittels sowie die Abgasnachbehandlung prüfen.",
    "sensor drift": "NOx-Signal mit einer Referenzmessung vergleichen.",
    "sensor stuck": "Sensor, Kabel und Steckverbindungen prüfen.",
    "High NOx": "Bei ähnlicher Last mit einer früheren Fahrt vergleichen. Auch ohne Änderung kann der Wert erhöht sein.",
    "Data issue": "Datenqualität, Zeitachse und Einheiten prüfen. Fehlende Werte sind kein Entwarnungssignal.",
    "No alert": "Prüfbedingungen und Fehlercodes kontrollieren. Ein unauffälliger Verlauf schließt einen Fehler nicht aus.",
}


def brief(item, de=False):
    ev = wf.current(item)

    def text(en, ge):
        return ge if de else en

    def tr(v):
        return DE.get(v, v) if de else v

    def pair(k, v):
        return f"<p><b>{esc(k)}</b> &nbsp; {esc(str(v))}</p>"

    title = text("Engineering review", "Technische Prüfung")
    action = DE_ACTION.get(item.get("kind") or item["category"], "Daten und Befund prüfen.") if de else item["action"]
    forecast = item.get("forecast_values")
    horizon = (
        f"{forecast[1]:.2f}× ({forecast[0]:.2f}–{forecast[2]:.2f}×)"
        if forecast
        else text("Withheld", "Nicht verfügbar")
    )
    demo = "DEMO · " if item["demo"] else ""
    report = f"<h2>{demo}NOxPrint {wf.VERSION} / {title}</h2><h1>{esc(item['trip'])}</h1>"
    report += pair(text("Run", "Messfahrt"), f"{item['file']} · {item.get('asset') or '—'} · {item.get('date') or '—'}")
    report += pair(text("Finding", "Befund"), tr(item.get("kind") or item["category"]))
    report += pair(
        text("Flagged checks", "Auffällige Prüfungen"),
        item["flags"] if item["chart"] else text("Unscored", "Nicht bewertet"),
    )
    if item["chart"]:
        report += pair(text("Peak screening score", "Höchster Modellwert"), item["peak"])
    if item.get("peer_value") is not None:
        report += pair("NOx / CO2 · 250–300 °C", f"{item['peer_value']:.3f} g/kg")
    report += pair(text("30 min relative to baseline", "30 min relativ zum Ausgangswert"), horizon)
    report += pair(text("Next check", "Nächster Prüfschritt"), action)
    report += pair(
        text("Owner", "Zuständig"),
        (ev["owner"] or "—") + " · " + tr(ev["state"]) + " · " + tr(ev.get("priority", "Routine")),
    )
    if item.get("service"):
        report += pair(text("Service record", "Wartung"), item["service"])
    if item["chart"]:
        report += f"<h3>{text('Diagnostic score / elapsed hours', 'Modellwert / Stunden seit Start')}</h3><!--GRAPH-->"
    report += pair(
        text("Original evidence (English)", "Originalbefund (Englisch)"),
        " ".join((item["detail"], item["checks"], item["source"])),
    )
    if item["history"]:
        report += f"<h3>{text('Review history', 'Prüfverlauf')}</h3>"
    for step in reversed(item["history"]):
        report += pair(f"{step['time']} · {step['reviewer']} → {step['owner']} · {tr(step['state'])}", step["note"])
        if step.get("attachment"):
            report += pair(text("Attachment reference", "Anlagenverweis"), step["attachment"] + " · " + step["hash"])
    report += pair(text("Case", "Vorgang"), item["id"])
    report += pair("UTC", wf.utc())
    report += f"<p>{text(wf.LIMITS, 'Prototyp zur Vorprüfung. Unabhängig bestätigen. Keine Sicherheits- oder Konformitätsbewertung.')}</p>"
    return report


def html(item, de=False):
    if not de:
        return handoff(item).replace(
            "<footer>",
            f"<p>Asset {esc(item.get('asset', ''))} · {esc(item.get('date', ''))} · {esc(wf.current(item).get('priority', 'Routine'))}</p><p>{esc(item.get('service', ''))}</p><footer>",
        )
    return (
        '<!doctype html><html lang="de"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" '
        "content=\"default-src 'none';style-src 'unsafe-inline'\"><title>NOxPrint · Prüfbericht</title>"
        "<style>body{font:16px/1.45 Segoe UI,sans-serif;max-width:820px;margin:30px auto;padding:20px;color:#183349;overflow-wrap:anywhere}h2,h3{color:#007667}svg{width:100%;height:auto}</style>"
        "<body>" + brief(item, True).replace("<!--GRAPH-->", plot(item)) + "</body></html>"
    )


def pdf(item, de=False):
    from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QUrl, Qt
    from PySide6.QtGui import QPdfWriter, QTextDocument, QPageSize, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    writer = QPdfWriter(buf)
    writer.setPageSize(QPageSize(QPageSize.A4))
    writer.setResolution(96)
    writer.setTitle("NOxPrint " + item["id"][:10])
    doc = QTextDocument()
    doc.setDefaultStyleSheet("body{font:10pt 'Segoe UI';color:#153247} h2,h3{color:#006c67}p{margin:6px 0}")
    if item["chart"]:
        chart = QImage(1600, 328, QImage.Format_ARGB32)
        chart.fill(Qt.white)
        painter = QPainter(chart)
        QSvgRenderer(QByteArray(plot(item).encode())).render(painter)
        painter.end()
        doc.addResource(QTextDocument.ImageResource, QUrl("case:chart"), chart)
    doc.setHtml(
        "<body>"
        + brief(item, de).replace("<!--GRAPH-->", '<img width="600" height="123" src="case:chart">')
        + "</body>"
    )
    doc.print_(writer)
    del writer
    buf.close()
    return bytes(buf.data())


def excel(items, de=False):
    import xlsxwriter

    out = BytesIO()
    book = xlsxwriter.Workbook(out, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False})
    head = book.add_format({"bg_color": "#102638", "font_color": "#FFFFFF", "bold": True, "valign": "vcenter"})
    alert = book.add_format({"bg_color": "#FCE7CB", "font_color": "#883600"})

    def sheet(title, headers, widths):
        ws = book.add_worksheet(title)
        ws.set_row(0, 26)
        ws.write_row(0, 0, headers, head)
        ws.freeze_panes(1, 1)
        for i, w in enumerate(widths):
            ws.set_column(i, i, w)
        return ws

    main = sheet(
        "Flotte" if de else "Fleet",
        (
            "Messfahrt,Motor,Datum,Befund,Status,Zuständig,Priorität,Alarme,Prüfungen,Maximum,Prognose 30 min,NOx g/kg,Datei,Vorgang,Demo"
            if de
            else "Trip,Asset,Date,Finding,State,Owner,Priority,Flagged,Checks,Peak,30 min × usual,Peer g/kg,Input file,Case ID,Demo"
        ).split(","),
        [24, 19, 15, 25, 24, 21, 15, 13, 13, 14, 20, 14, 30, 68, 10],
    )
    events = sheet(
        "Verlauf" if de else "Reviews",
        [
            "ID",
            "UTC",
            "Status",
            "Prüfer" if de else "Reviewer",
            "Zuständig" if de else "Owner",
            "Notiz" if de else "Note",
            "Anhang SHA-256" if de else "Attachment SHA-256",
            "Priorität" if de else "Priority",
            "Anhang" if de else "Attachment",
        ],
        [68, 24, 25, 18, 18, 68, 68, 14, 32],
    )
    k = 1

    def tr(v):
        return DE.get(v, v) if de else v

    for j, item in enumerate(items, 1):
        ev = wf.current(item)
        predicted = item.get("forecast_values")
        chart = item["chart"]
        main.write_row(
            j,
            0,
            [
                item["trip"],
                item.get("asset"),
                item.get("date"),
                tr(item.get("kind") or item["category"]),
                tr(ev["state"]),
                ev["owner"],
                tr(ev.get("priority", "Routine")),
                sum(p[2] for p in chart) if chart else None,
                len(chart),
                max(p[1] for p in chart) if chart else None,
                predicted[1] if predicted else None,
                item.get("peer_value"),
                item["file"],
                item["id"],
                item["demo"],
            ],
            alert if item["category"] != "No alert" else None,
        )
        for h in item["history"]:
            events.write_row(
                k,
                0,
                [
                    item["id"],
                    h["time"],
                    tr(h["state"]),
                    h["reviewer"],
                    h["owner"],
                    h["note"],
                    h.get("hash", ""),
                    tr(h.get("priority", "Routine")),
                    h.get("attachment", ""),
                ],
            )
            k += 1
    if items:
        main.autofilter(0, 0, len(items), 14)
    book.close()
    return out.getvalue()


def save(target, items, selected, de=False):
    kind = target.suffix.lower()
    if kind == ".xlsx":
        content = excel(items, de)
    elif kind == ".pdf":
        content = pdf(selected, de)
    elif kind == ".html":
        content = html(selected, de).encode("utf8")
    else:
        raise ValueError("Select an HTML, PDF or XLSX file.")
    with target.open("xb") as out:
        out.write(content)


def publish(folder, items, run):
    """Only explicit opt-in folders receive unattended local reports."""
    rule = wf.setting(folder, "export")
    if not rule or not rule["directory"] or not items:
        return None
    dest = Path(rule["directory"]).resolve()
    if dest == folder.resolve() or not dest.is_dir():
        raise ValueError("Choose an existing output folder separate from the input folder.")
    suffix = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    path = dest / ("NOxPrint-" + suffix)
    path.mkdir()
    save(path / "fleet.xlsx", items, items[0], rule["de"])
    for item in items:
        if wf.active(item):
            save(path / (item["id"][:16] + ".html"), items, item, rule["de"])
    (path / "complete.json").write_text(json.dumps(run, indent=2), encoding="utf8")
    return path
