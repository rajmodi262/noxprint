"""NOxPrint Studio. One case selection across all engineering views."""

from pathlib import Path
import sys
from datetime import date
from functools import partial

from PySide6.QtCore import Qt, QTimer, QSize, QUrl, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QIcon, QShortcut, QDesktopServices
from PySide6.QtWidgets import (
    QMainWindow,
    QApplication,
    QVBoxLayout,
    QGridLayout,
    QLabel,
    QDialog,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QMessageBox,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QSlider,
    QLineEdit,
    QCheckBox,
    QGraphicsOpacityEffect,
)

from . import workflow as wf, intelligence as iq, reports, csv_input, analyse
from .instruments import Atlas, Trace, VIEWS, icon
from .workbench import button, label, row, box, Scan, Review, Workbench
from .csv_dialog import CsvDialog

PAGES = [
    "Command center",
    "Engine explorer",
    "Diagnostics",
    "Forecasting",
    "Data studio",
    "Automation",
    "Investigations",
    "Reports",
    "Validation",
]
WATCH = ["Off", "Every minute", "Every 5 minutes", "Every 15 minutes", "Every hour"]
HINTS = [
    "Campaign overview",
    "Component inspection",
    "Model evidence",
    "30-minute outlook",
    "Signal quality",
    "Folder monitor",
    "Shift review",
    "Engineering handoff",
    "Performance & limits",
]
CSS = """
QWidget {color:INK;font:14px 'Segoe UI'}
QWidget#studio,QDialog,QWidget#page {background:BG}
QFrame#rail {background:#0c1c2c;border:none}
QFrame#panel {background:PANEL;border:1px solid EDGE;border-radius:12px}
QFrame#top {background:PANEL;border-bottom:1px solid EDGE}
QFrame#note {background:TINT;border-radius:8px}
QLabel{background:transparent}
QLabel#brand {font-size:26px;font-weight:700;color:#f6fcff}
QLabel#railTag{color:#80a1b7;font-size:11px;font-weight:650;letter-spacing:1px}
QLabel#brandSub{color:#59dacf;font-size:12px;font-weight:600}
QLabel#title{font-size:23px;font-weight:650}
QLabel#strong{font-size:16px;font-weight:650}
QLabel#cap{font-size:11px;font-weight:650;letter-spacing:1px;color:MUTED}
QLabel#muted{font-size:13px;color:MUTED}
QLabel#kpi{font-size:27px;font-weight:670}
QLabel#teal{color:TEAL;font-weight:650}
QLabel#warn{color:WARN;font-weight:650}
QLabel#badge{color:TEAL;background:TINT;padding:5px 9px;border-radius:5px;font-size:12px;font-weight:650}
QPushButton{color:INK;background:PANEL;border:1px solid EDGE;border-radius:7px;font-weight:600;padding:7px 12px}
QPushButton:hover{background:TINT;border-color:TEAL}
QPushButton#main{background:#00786f;color:white;border:1px solid #00786f}
QPushButton#main:hover{background:#006760}
QPushButton#nav,QPushButton#here{background:transparent;color:#c2d3e0;padding:10px 8px;border:none;text-align:left}
QPushButton#nav:hover{background:#172e45;color:white}
QPushButton#here{background:#1d414e;color:white;border-left:3px solid #50ddc9;padding-left:5px}
QPushButton:disabled{color:#8594a3}
QPushButton:focus,QComboBox:focus,QLineEdit:focus{border:1px solid #18b6a0}
QLineEdit,QComboBox,QDateEdit,QSpinBox,QPlainTextEdit{color:INK;background:PANEL;border:1px solid EDGE;border-radius:6px;padding:7px}
QComboBox QAbstractItemView {background:PANEL;color:INK;selection-background-color:#096963;selection-color:white;outline:none}
QCheckBox{spacing:8px}
QScrollArea{background:transparent;border:0}
QTableWidget{border:none;background:PANEL;gridline-color:EDGE;alternate-background-color:BG;selection-background-color:TINT;selection-color:INK;outline:none}
QTableWidget::item{padding:3px 7px;border:0;border-bottom:1px solid EDGE}
QTableWidget::item:hover{background:TINT}
QHeaderView{background:PANEL;border:0}
QHeaderView::section{background:BG;color:MUTED;font:600 12px 'Segoe UI';border:0;padding:7px;text-align:left}
QScrollBar:vertical{width:9px;background:transparent}
QScrollBar::handle:vertical{background:#70889c;min-height:28px;border-radius:4px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0}
QSlider::groove:horizontal{height:5px;border-radius:2px;background:EDGE}
QSlider::sub-page:horizontal{background:#0fae9e}
QSlider::handle:horizontal{width:14px;background:#0b9b8a;margin:-5px 0;border-radius:7px}
"""


def style(dark):
    palette = (
        ("#e9f1fa", "#0f1e2c", "#182b3c", "#2b4356", "#a1bacf", "#1c434b", "#62e4ce", "#ffbc76")
        if dark
        else ("#152e44", "#f0f4f7", "#ffffff", "#dae4eb", "#536a80", "#e0f4f0", "#057668", "#af5218")
    )
    s = CSS
    for key, value in zip(("INK", "BG", "PANEL", "EDGE", "MUTED", "TINT", "TEAL", "WARN"), palette):
        s = s.replace(key, value)
    return s


def card(title="", pad=16):
    w, stack = box("panel", pad=pad, spacing=9)
    if title:
        stack.addWidget(label(title, "strong"))
    return w, stack


def note(layout, text):
    w, stack = box("note", pad=12)
    stack.addWidget(label(text, "", True))
    layout.addWidget(w)


def paragraph(layout, text, kind="muted"):
    layout.addWidget(label(text, kind, True))


def grid(layout, widgets, columns=2):
    area = QGridLayout()
    area.setSpacing(13)
    for i, w in enumerate(widgets):
        area.addWidget(w, i // columns, i % columns)
        area.setColumnStretch(i % columns, 1)
    layout.addLayout(area)


def table(headers, records, rows=6):
    t = QTableWidget(len(records), len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().hide()
    t.setShowGrid(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setTextElideMode(Qt.ElideMiddle)
    t.setAlternatingRowColors(False)
    t.verticalHeader().setDefaultSectionSize(37)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    t.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    t.horizontalHeader().setMinimumSectionSize(94)
    t.setFixedHeight(41 + 37 * max(1, min(len(records), rows)))
    for i, values in enumerate(records):
        for j, v in enumerate(values):
            cell = QTableWidgetItem(str(v))
            if j == 0 or v in ("Pattern", "High NOx", "Data issue", "Urgent"):
                font = cell.font()
                font.setBold(True)
                cell.setFont(font)
            t.setItem(i, j, cell)
    return t


def series(signal):
    return [[(i + 0.5) / 60, v] for i, v in enumerate(signal["series"])]


def fmt(x, digits=2):
    return f"{x:.{digits}f}" if x is not None else "—"


def metrics(layout, *values):
    tiles = []
    for name, value, desc in values:
        w, stack = card(pad=13)
        stack.setSpacing(2)
        stack.addWidget(label(name.upper(), "cap"))
        stack.addWidget(label(str(value), "kpi"))
        paragraph(stack, desc)
        tiles.append(w)
    grid(layout, tiles, len(tiles))


class Identity(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        item = parent.item
        self.setWindowTitle("Identify this run")
        self.resize(470, 260)
        layout = QVBoxLayout(self)
        layout.addWidget(label(item["trip"], "strong", True))
        paragraph(
            layout,
            "Use a stable, de-identified engine ID. The observation date and service note belong to this recording only.",
        )
        self.asset = QLineEdit(item["asset"])
        self.asset.setPlaceholderText("Engine ID")
        self.day = QDateEdit()
        self.day.setDate(date.fromisoformat(item["date"] or date.today().isoformat()))
        self.day.setDisplayFormat("yyyy-MM-dd")
        self.day.setCalendarPopup(True)
        self.service = QLineEdit(item["service"])
        self.service.setPlaceholderText("Service event or test context (optional)")
        row(layout, self.asset, self.day)
        layout.addWidget(self.service)
        row(layout, None, button("Cancel", self.reject), button("Save identity", self.save, "main"))

    def save(self):
        try:
            wf.identity(
                self.parent().folder,
                self.parent().item,
                self.asset.text(),
                self.day.date().toString("yyyy-MM-dd"),
                self.service.text(),
            )
        except Exception as exc:
            return QMessageBox.warning(self, "Identity not saved", str(exc))
        self.accept()


class Studio(QMainWindow):
    def __init__(self, folder=wf.DEMO):
        super().__init__()
        self.setWindowTitle(f"NOxPrint {wf.VERSION}   /   Diesel engineering studio")
        self.setWindowIcon(QIcon(str(Path(__file__).with_name("noxprint.ico"))))
        size = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1440, size.width() - 40), min(936, size.height() - 56))
        self.setMinimumSize(960, 590)
        self.dark = False
        self.page = 0
        self.worker = self.folder = self.item = self.lab = None
        self.view = "engine"
        self.items = []
        self.summary = {}
        self.watch = QTimer(self)
        self.watch.timeout.connect(self.monitor)
        self.play = QTimer(self)
        self.play.setInterval(105)
        self.play.timeout.connect(self.advance)
        self.stamp = None
        self.auto = False
        self.status = ""
        self.filter_kind = "All"
        self.query = ""
        base, body = box("studio", True, spacing=0)
        self.setCentralWidget(base)
        rail, stack = box("rail", pad=12, spacing=4)
        rail.setFixedWidth(199)
        body.addWidget(rail)

        def tag(text, kind="railTag"):
            w = label(text, kind)
            w.setContentsMargins(10, 3, 0, 3)
            stack.addWidget(w)

        tag("NOxPrint", "brand")
        tag(f"ENGINEERING   /   {wf.VERSION}", "brandSub")
        self.nav = []
        for i, name in enumerate(PAGES):
            if i in (0, 4, 6):
                stack.addSpacing(9)
                tag({0: "MONITOR", 4: "OPERATIONS", 6: "ENGINEERING"}[i])
            b = button("  " + name, partial(self.go, i), "nav")
            b.setIcon(icon(i))
            b.setIconSize(QSize(19, 19))
            self.nav.append(b)
            stack.addWidget(b)
        stack.addStretch()
        lab = button("  Simulation lab", self.open_lab, "nav")
        lab.setIcon(icon(9))
        stack.addWidget(lab)
        self.theme = button("  Dark mode", self.toggle, "nav")
        stack.addWidget(self.theme)
        self.rail = rail
        self.tags = [x for x in rail.findChildren(QLabel) if x.objectName() == "railTag"]
        center, v = box(spacing=0)
        body.addWidget(center, 1)
        top, h = box("top", True, 12, 10)
        h.setContentsMargins(22, 12, 22, 12)
        self.heading = label("Command center", "title")
        self.source = label("DEMO", "badge")
        self.choice = QComboBox()
        self.choice.setMinimumWidth(123)
        self.choice.setMaximumWidth(210)
        self.choice.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.choice.setAccessibleName("Selected trip")
        self.choice.currentIndexChanged.connect(self.pick)
        self.refresh = button("Refresh", self.reload)
        self.open = button("Open folder", self.choose, "main")
        self.demo = button("Demo", lambda: self.start(wf.DEMO))
        for widget in (self.heading, None, self.source, self.choice, self.demo, self.refresh, self.open):
            if widget:
                h.addWidget(widget)
            else:
                h.addStretch()
        v.addWidget(top)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        v.addWidget(self.scroll, 1)
        foot, fl = box("top", True, 6)
        self.stats = label("Preparing recordings…", "muted", True)
        fl.addWidget(self.stats, 1)
        fl.addWidget(label("Screening only  ·  Confirm independently   ", "muted"))
        v.addWidget(foot)
        QShortcut("Ctrl+O", self, activated=self.choose)
        QShortcut("F5", self, activated=self.reload)
        QShortcut("Ctrl+R", self, activated=self.record)
        for j in range(9):
            QShortcut("Ctrl+" + str(j + 1), self, activated=partial(self.go, j))
        self.setStyleSheet(style(False))
        self.start(Path(folder).resolve())

    def resizeEvent(self, event):
        if hasattr(self, "tags"):
            for tag in self.tags:
                tag.setVisible(self.height() > 705)
            self.demo.setVisible(self.folder != wf.DEMO)
        super().resizeEvent(event)

    open_lab = Workbench.open_lab
    choose = Workbench.choose
    reload = Workbench.reload

    def closeEvent(self, event):
        if self.worker:
            self.stats.setText("Wait for the current scan before closing.")
            event.ignore()
            return
        self.watch.stop()
        self.play.stop()
        super().closeEvent(event)

    def toggle(self):
        self.dark = not self.dark
        self.theme.setText("  Light mode" if self.dark else "  Dark mode")
        self.setStyleSheet(style(self.dark))
        if not self.worker:
            self.draw()

    def start(self, folder):
        if self.worker:
            return
        self.resume_watch = self.watch.isActive()
        self.watch.stop()
        self.pending_stamp = self.signature(folder)
        self.play.stop()
        self.worker = Scan(folder)
        self.worker.progress.connect(self.progress)
        self.worker.finished.connect(self.finish)
        for w in (self.open, self.demo, self.refresh, self.choice, self.scroll):
            w.setEnabled(False)
        self.stats.setText("Reading the folder…")
        self.worker.start()

    def progress(self, n, total):
        self.stats.setText(f"Reading {n + 1} of {total} files…")

    def finish(self):
        job = self.worker
        self.worker = None
        job.deleteLater()
        for w in (self.open, self.demo, self.refresh, self.choice, self.scroll):
            w.setEnabled(True)
        if job.error:
            if self.resume_watch:
                self.watch.start()
            self.choice.setEnabled(bool(self.items))
            self.stats.setText("Scan failed  ·  " + job.error)
            if not self.auto:
                QMessageBox.warning(self, "Scan failed", job.error)
            self.auto = False
            return
        self.auto = False
        keep = self.item["id"] if self.folder == job.folder and self.item else ""
        if self.folder != job.folder:
            self.filter_kind = "All"
            self.query = ""
        self.folder = job.folder
        self.stamp = self.pending_stamp
        self.items, self.summary = job.result
        s = self.summary
        self.source.setText("DEMO" if self.folder == wf.DEMO else "LOCAL")
        self.source.setToolTip(str(self.folder))
        self.demo.setVisible(self.folder != wf.DEMO)
        self.stats.setText(
            f"{s['files']} files   ·   {s['reused']} reused   ·   {s['errors']} import errors   ·   {s['seconds']:.2f} s   ·   {s['utc'][11:19]} UTC"
            + ("   ·   Reports saved" if job.published else "")
        )
        if job.export_error:
            self.stats.setText("Export failed   ·   " + job.export_error)
        if keep and not any(it["id"] == keep for it in self.items):
            # Re-importing a file or mapping changes its case ID. Keep the same run in view.
            keep = next(
                (it["id"] for it in self.items if (it["file"], it["trip"]) == (self.item["file"], self.item["trip"])),
                "",
            )
        self.fill_choice(keep)
        self.set_watch()
        self.draw()

    def fill_choice(self, keep):
        self.choice.blockSignals(True)
        self.choice.clear()
        for i in self.items:
            self.choice.addItem((i["asset"] + " / " if i["asset"] else "") + i["trip"], i["id"])
        self.choice.setCurrentIndex(max(0, self.choice.findData(keep)))
        self.choice.blockSignals(False)
        self.item = self.items[self.choice.currentIndex()] if self.items else None

    def pick(self, i):
        if i >= 0 and self.items:
            self.item = self.items[i]
            self.draw()

    def go(self, page):
        if self.worker:
            return
        self.page = page
        self.draw()

    def open_case(self, item, page=2):
        self.page = page
        i = self.choice.findData(item["id"])
        if i == self.choice.currentIndex():
            self.draw()
        else:
            self.choice.setCurrentIndex(i)

    def draw(self):
        self.play.stop()
        self.heading.setText(PAGES[self.page])
        self.choice.setEnabled(bool(self.items))
        for j, b in enumerate(self.nav):
            b.setObjectName("here" if j == self.page else "nav")
            b.style().unpolish(b)
            b.style().polish(b)
        page, self.body = box("page", pad=18, spacing=13)
        if not self.folder:
            paragraph(self.body, "Choose a folder of completed recordings.")
        elif not self.items and self.page not in (4, 5, 8):
            note(
                self.body,
                "No recordings in this folder. Choose another folder or open Data studio to check accepted formats.",
            )
        else:
            (
                self.home,
                self.explorer,
                self.diagnostics,
                self.forecasting,
                self.data,
                self.automation,
                self.investigations,
                self.output,
                self.validation,
            )[self.page]()
        self.body.addStretch()
        previous = self.scroll.takeWidget()
        if previous:
            previous.hide()
            previous.deleteLater()
        self.scroll.setWidget(page)
        self.scroll.verticalScrollBar().setValue(0)
        effect = QGraphicsOpacityEffect(page)
        page.setGraphicsEffect(effect)
        self.fade = QPropertyAnimation(effect, b"opacity", page)
        self.fade.setDuration(160)
        self.fade.setStartValue(0.57)
        self.fade.setEndValue(1.0)
        self.fade.setEasingCurve(QEasingCurve.OutCubic)
        self.fade.finished.connect(lambda: effect.setEnabled(False))
        self.fade.start()

    def record(self):
        if self.worker or not self.item:
            return
        if self.page == 6 and not self.review_button.isEnabled():
            return
        if Review(self, self.item).exec():
            self.items.sort(key=wf.queue_order)
            self.fill_choice(self.item["id"])
            self.draw()

    def identify(self):
        if Identity(self).exec():
            self.fill_choice(self.item["id"])
            self.draw()

    def inspect(self, name):
        self.view = name
        self.go(1)

    def home(self):
        s = self.summary
        items = self.items
        attention = [it for it in items if wf.active(it)]
        metrics(
            self.body,
            ("Recordings", s["trips"], f"{len(set(i['asset'] for i in items if i['asset']))} linked engine IDs"),
            ("Change alerts", s["alerts"], f"{s['scored']} trips scored"),
            ("Unscored", len(items) - s["scored"], "Excluded from rates"),
            ("Needs review", len(attention), "Open investigations"),
        )
        hero = Atlas()
        hero.picked.connect(self.inspect)
        card1, v = card(pad=14)
        i = self.item
        row(v, label(i["trip"][:23], "strong"), None, label(i["category"], "badge"))
        if i["chart"]:
            row(
                v,
                label("Diagnostic score", "muted"),
                None,
                label(i["flags"] + " flagged", "warn" if i["category"] == "Pattern" else "teal"),
            )
            v.addWidget(Trace(i["chart"], self.dark, i["threshold"], 123))
        else:
            paragraph(v, i["detail"][:200])
            v.addStretch()
        row(v, label(i["title"], "strong", True), button("Inspect", lambda: self.go(2), "main")).setStretch(0, 1)
        card1.setFixedHeight(266)
        grid(self.body, [hero, card1])
        queue, q = card(pad=13)
        row(
            q,
            label("Review queue", "strong"),
            label(f" {len(attention)} active", "teal"),
            None,
            button("All investigations", lambda: self.go(6)),
        )
        t = table(
            ["Recording", "Screening", "Flagged", "30 min outlook", "Review state", "Owner"],
            [
                [
                    x["trip"],
                    x["category"],
                    x["flags"],
                    x["forecast"],
                    wf.current(x)["state"],
                    wf.current(x)["owner"] or "—",
                ]
                for x in items
            ],
        )
        t.cellClicked.connect(lambda n, c: self.open_case(items[n]))
        q.addWidget(t)
        self.body.addWidget(queue)
        paragraph(
            self.body,
            "Select a row to see the evidence. A quiet run can still have elevated NOx. Check operating conditions before drawing conclusions.",
        )

    def explorer(self):
        i = self.item
        picks = QComboBox()
        picks.addItems(list(VIEWS.values()))
        picks.setCurrentText(VIEWS[self.view])
        picks.currentIndexChanged.connect(lambda j: self.inspect(list(VIEWS)[j]))
        slider = QSlider(Qt.Horizontal)
        slider.setRange(0, 20)
        slider.setAccessibleName("Assembly separation")
        slider.setValue(20 if self.view == "assembly" else 0)
        row(
            self.body,
            picks,
            label("Separate parts", "muted"),
            slider,
            button("Play film", self.movie),
            button("Open lab", self.open_lab),
        )
        self.atlas = Atlas(self.view, True)
        self.atlas.picked.connect(self.inspect)

        def separate(value):
            self.atlas.explode(value)
            self.view = self.atlas.view
            picks.blockSignals(True)
            picks.setCurrentText(VIEWS[self.view])
            picks.blockSignals(False)

        slider.valueChanged.connect(separate)
        if slider.value():
            separate(slider.value())
        self.body.addWidget(self.atlas)
        paragraph(
            self.body,
            "Blender illustration of a generic inline six. Rotation and part separation use rendered frames. Sensor charts below belong to the selected recording.",
        )
        available = i.get("signals", {})
        if not available:
            return note(self.body, "No valid telemetry. Review Data studio.")
        default = {
            "comb": "exhaust_c",
            "flow": "co2_gs",
            "sensor": "nox_ppm",
            "chamber": "exhaust_c",
            "crank": "fuel_gs",
            "cutaway": "co2_gs",
        }.get(self.view, "nox_ppm")
        keys = list(available)
        self.ch = QComboBox()
        self.ch.addItems([iq.CHANNELS[k] for k in keys])
        self.ch.setCurrentIndex(keys.index(default) if default in keys else 0)
        self.ch.currentIndexChanged.connect(self.update_signal)
        w, stack = card(pad=14)
        self.readout = label("", "teal")
        self.transport = button("Play", self.start_play)
        self.timeline = QSlider(Qt.Horizontal)
        self.timeline.setAccessibleName("Elapsed minutes")
        self.timeline.setRange(0, len(available[keys[0]]["series"]) - 1)
        self.timeline.setValue(min(self.timeline.maximum(), int(60 * i.get("peak_h", 0))))
        self.timeline.valueChanged.connect(self.seek)
        row(stack, self.ch, None, self.readout, self.transport)
        self.traces = QVBoxLayout()
        stack.addLayout(self.traces)
        stack.addWidget(self.timeline)
        paragraph(
            stack,
            "One-minute medians. Fewer than 30 readings leave a gap. Drag either plot to align the cursor. The second trace shows the model checks.",
        )
        self.body.addWidget(w)
        self.update_signal()
        self.components()

    def movie(self):
        root = Path(sys.executable).parent if getattr(sys, "frozen", False) else analyse.HOME / "film"
        path = root / "NOxPrint-3.0.mp4"
        if not path.exists() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            QMessageBox.information(self, "Walkthrough", "Open NOxPrint-3.0.mp4 in the Windows release folder.")

    def components(self):
        i = self.item
        signals = i.get("signals", {})
        w, stack = card("Component coverage")
        lines = []
        for name, needs, info in [
            ("SCR catalyst", ["exhaust_c", "nox_ppm", "co2_gs"], "Change screening" if i["chart"] else "Unscored"),
            ("NOx sensor", ["nox_ppm"], "Drift / stuck screening" if i["chart"] else "Unscored"),
            ("DPF", ["dpf_kpa"], "Pressure trend"),
            ("EGR", ["egr_cmd_pct", "egr_actual_pct"], "Command / actual"),
            ("DEF dosing", ["def_gs"], "Dosing rate"),
            ("Turbo", ["boost_kpa"], "Boost trend"),
            ("Fuel system", ["fuel_gs"], "Fuel flow"),
            ("Cylinder balance", [f"cylinder_{j}_c" for j in range(1, 7)], "Temperature spread"),
        ]:
            present = all(k in signals for k in needs)
            extra = ""
            if present and len(needs) in (2, 6):
                valid = [max(v) - min(v) for v in zip(*(signals[k]["series"] for k in needs)) if None not in v]
                if valid:
                    extra = f" · max Δ {max(valid):.1f}" + (" °C" if len(needs) == 6 else " pp")
                else:
                    extra = " · no overlap"
            lines.append([name, info + extra if present else "No data", ", ".join(needs)])
        stack.addWidget(table(["System", "Available evidence", "Input fields"], lines, 8))
        paragraph(
            stack,
            "Additional channels are descriptive. No component fault model is applied to DPF, EGR, DEF, boost, fuel flow or cylinder temperatures.",
        )
        self.body.addWidget(w)

    def update_signal(self):
        while self.traces.count():
            self.traces.takeAt(0).widget().deleteLater()
        signal = list(self.item["signals"].values())[self.ch.currentIndex()]
        self.active_values = signal["series"]
        self.sensor_trace = Trace(series(signal), self.dark, high=127)
        self.score_trace = Trace(self.item["chart"], self.dark, self.item.get("threshold"), high=104)
        self.score_trace.x0 = self.sensor_trace.x0
        self.score_trace.x1 = self.sensor_trace.x1
        for trace in (self.sensor_trace, self.score_trace):
            if trace.series:
                self.traces.addWidget(trace)
                trace.point.connect(lambda h: self.timeline.setValue(int(h * 60)))
        self.seek()

    def seek(self):
        pos = self.timeline.value()
        self.readout.setText(f"{pos // 60:02}:{pos % 60:02}   /   {fmt(self.active_values[pos])}")
        for trace in (self.sensor_trace, self.score_trace):
            trace.set_hour((pos + 0.5) / 60)

    def start_play(self):
        if self.play.isActive():
            self.play.stop()
            self.transport.setText("Play")
        else:
            if self.timeline.value() == self.timeline.maximum():
                self.timeline.setValue(0)
            self.transport.setText("Pause")
            self.play.start()

    def advance(self):
        if self.timeline.value() == self.timeline.maximum():
            self.start_play()
        else:
            self.timeline.setValue(self.timeline.value() + 1)

    def diagnostics(self):
        i = self.item
        top, stack = card()
        row(
            stack,
            label(i["title"], "title", True),
            button("Review", self.record, "main"),
            button("Handoff", lambda: self.go(7)),
        ).setStretch(0, 1)
        paragraph(
            stack,
            i["file"]
            + "   ·   "
            + (i["asset"] or "No engine ID")
            + "   ·   "
            + wf.current(i)["state"]
            + "   ·   "
            + i["id"][:12],
        )
        note(stack, i["action"])
        if i["chart"]:
            row(stack, label("Diagnostic score", "strong"), None, label(i["flags"] + " flagged", "warn"))
            stack.addWidget(Trace(i["chart"], self.dark, i["threshold"], 165))
            paragraph(stack, i["checks"] + f"  •  Alert above {i['threshold']:.4f}. Amber shows flagged checks.")
        paragraph(stack, i["detail"] + " " + i["source"])
        self.body.addWidget(top)
        if not i["chart"]:
            return self.quality()
        a, stack = card("Sensitivity at the peak")
        stack.addWidget(table(["Feature group", "Score change"], [[g, f"{v:+.4f}"] for g, v in i["drivers"]]))
        paragraph(
            stack,
            "Peak minus rescored value after replacing one feature group with this trip’s medians. Correlated inputs can interact. These differences do not add up to the score.",
        )
        b, v = card("Other evidence")
        paragraph(v, "At 250–300 °C  ·  " + i["peer"])
        if i.get("ranking"):
            for name, weight in i["ranking"]:
                row(v, label(name), None, label(f"{weight:.1%}", "teal"))
            paragraph(
                v,
                "Relative share of the three pattern outputs across flagged checks. These are uncalibrated model weights.",
            )
        paragraph(v, "Closest telemetry profiles", "strong")
        for dist, other in iq.neighbours(i, self.items):
            row(
                v,
                button(other["trip"][:21], lambda checked=False, x=other: self.open_case(x)),
                None,
                label(f"{dist:.2f}  ·  {other['category']}", "muted"),
            )
        paragraph(
            v,
            "Distance uses medians scaled by 25 °C, 5 g/s CO2 and 20 ppm NOx. Similarity alone does not establish the same cause.",
        )
        v.addStretch()
        grid(self.body, [a, b])
        self.longitudinal()
        if i["curve"]:
            w, stack = card("Estimated NOx removal by exhaust temperature")
            stack.addWidget(
                table(
                    ["Band midpoint", "First segment", "Later segment"],
                    [[f"{t:.1f} °C", fmt(b, 1), fmt(a, 1)] for t, b, a in i["curve"]],
                )
            )
            paragraph(
                stack,
                f"Percent relative to {'this trip’s cold reference' if i['own_ref'] else 'the fallback reference'} ({i['ref']:.3f} g/kg). Estimates can be negative. A measured upstream reference is required for confirmation.",
            )
            self.body.addWidget(w)

    def longitudinal(self):
        i = self.item
        w, stack = card()
        row(stack, label("Engine history", "strong"), None, button("Set engine ID and date", self.identify))
        group = [x for x in self.items if x["asset"] and x["asset"] == i["asset"]]
        if not group:
            paragraph(
                stack,
                "Identify at least two dated runs from this engine to compare before and after service. Files are never linked by name alone.",
            )
        else:
            group.sort(key=lambda x: x["date"])
            rows = []
            for prior in group:
                c = iq.compare(prior, i)
                rows.append(
                    [
                        prior["date"],
                        prior["trip"],
                        prior["service"] or "—",
                        f"{c['seconds'] / 60:.1f} min" if c else "—",
                        f"{c['before']:.3f} → {c['after']:.3f}" if c else "—",
                    ]
                )
            stack.addWidget(table(["Date", "Run", "Service", "Overlap", "NOx g/kg"], rows))
            paragraph(
                stack,
                "Earlier runs versus this run. Same 25 °C and 5 g/s CO2 bins at 250–400 °C, at least 120 seconds per bin and 300 matched seconds total. Each pair uses the smaller bin duration. Operating differences can remain.",
            )
        self.body.addWidget(w)

    def forecasting(self):
        i = self.item
        metrics(
            self.body,
            ("Next 30 min", i["forecast"], i["interval"]),
            ("Recent median", fmt(i.get("persistence")), "Simple baseline · × usual"),
            ("Reference", i["baseline"].split(" ")[0], "NOx g/kg CO2"),
        )
        w, stack = card("Observed NOx per kg of CO2")
        if i.get("ratio"):
            stack.addWidget(Trace(i["ratio"], self.dark, high=180, unit="g/kg"))
        if not i.get("forecast_values"):
            note(
                stack,
                "Forecast withheld. A scored trip and 60 recent usable windows within 90 minutes are required. Gaps over five minutes or a stale final reading block the estimate.",
            )
        else:
            paragraph(
                stack,
                "The outlook is relative to this run’s first-half median. Its range is an estimate for the next half hour under continuing operation. It cannot predict time to failure.",
            )
        self.body.addWidget(w)
        self.replay_block([i], "Within-run replay")
        self.replay_block(self.items, "Campaign replay")
        rows = i.get("backtest", [])
        if rows:
            w, stack = card("Forecast replay by origin")
            stack.addWidget(
                table(
                    ["Hour", "Low", "Model", "High", "Observed", "Persistence"], [[fmt(z, 3) for z in r] for r in rows]
                )
            )
            self.body.addWidget(w)

    def replay_block(self, items, title):
        summary = iq.replay(items)
        w, stack = card(title)
        candidates = sum(i.get("origins", 0) for i in items)
        if summary:
            n, model, base, coverage = summary
            paragraph(
                stack,
                f"{n} of {candidates} candidate origins   ·   Mean absolute error in multiples of usual   ·   Model {model:.3f}    Recent median {base:.3f}    Range coverage {coverage:.1%}",
                "teal",
            )
        else:
            paragraph(stack, f"No evaluable half-hour targets across {candidates} candidate origins.")
        paragraph(
            stack,
            "Replay every fifth usable window after the history gate. Each target needs 20 fully future windows. Overlapping origins and a retrospectively chosen trip split limit conclusions.",
        )
        self.body.addWidget(w)

    def quality(self):
        i = self.item
        w, stack = card("Signal coverage")
        if i.get("signals"):
            paragraph(
                stack,
                f"{i['eligible']:,} / {i['rows']:,} eligible seconds   ·   {i['cold']:,} cold   ·   {i['regen']:,} regeneration   ·   {i['zero']:,} zero checks. Exclusions can overlap.",
            )
            stack.addWidget(
                table(
                    ["Signal and unit", "Valid", "Low", "Median", "High"],
                    [
                        [iq.CHANNELS[k], f"{s['valid'] / i['rows']:.1%}", fmt(s["lo"]), fmt(s["median"]), fmt(s["hi"])]
                        for k, s in i["signals"].items()
                    ],
                )
            )
        else:
            paragraph(stack, i["detail"] or "No signal coverage.")
        if i.get("outside"):
            note(stack, "Outside training range  ·  " + ", ".join(i["outside"]))
        paragraph(stack, i["source"])
        self.body.addWidget(w)

    def data(self):
        w, stack = card("Recording folder")
        paragraph(stack, str(self.folder))
        paragraph(
            stack,
            "One row per second. CSV/TXT, EPA workbooks or NOxPrint Parquet. A CSV uses estimated mass, a 250 °C cold threshold and no regeneration or zero-check flags. Inspect the mapping before interpretation.",
        )
        if self.item:
            i = self.item
            row(stack, label(i["file"], "strong", True), button("Identify run", self.identify)).setStretch(0, 1)
            if Path(i["file"]).suffix.lower() in (".csv", ".txt"):
                row(
                    stack,
                    button("Map columns & units", self.mapping, "main"),
                    button("Reset mapping", lambda: self.apply_mapping({})),
                    None,
                )
            if i.get("sha256"):
                paragraph(stack, "SHA-256   " + i["sha256"])
        self.body.addWidget(w)
        if self.item:
            self.quality()
            self.longitudinal()
        w, stack = card("Optional channels")
        paragraph(
            stack,
            "Add numeric columns using the exact field names and units below. These signals are inspected separately from the frozen model.",
        )
        stack.addWidget(table(["Field", "Unit"], [[k, v] for k, v in iq.CHANNELS.items() if k not in csv_input.FIELDS]))
        self.body.addWidget(w)

    def mapping(self):
        try:
            dlg = CsvDialog(csv_input.read(self.folder / self.item["file"]), self.item["file"], self)
            prior = wf.setting(self.folder, "mapping:" + self.item["file"]) or {}
            for key, (col, unit) in prior.items():
                c, u = dlg.pick[key]
                c.setCurrentIndex(max(0, c.findData(col)))
                u.setCurrentText(unit)
            if dlg.exec():
                self.apply_mapping({k: [c.currentData(), u.currentText()] for k, (c, u) in dlg.pick.items()})
        except Exception as exc:
            QMessageBox.warning(self, "Unable to map", str(exc))

    def apply_mapping(self, mapping):
        try:
            wf.setting(self.folder, "mapping:" + self.item["file"], mapping)
        except Exception as exc:
            return QMessageBox.warning(self, "Mapping not saved", str(exc))
        self.reload()

    def set_watch(self):
        config = wf.setting(self.folder, "watch") or 0
        if config:
            self.watch.start([0, 1, 5, 15, 60][config] * 60000)

    def signature(self, folder=None):
        try:
            return sorted(
                (p.name, p.stat().st_mtime_ns, p.stat().st_size)
                for p in (folder or self.folder).iterdir()
                if p.is_file() and p.suffix.lower() in wf.batch.KINDS
            )
        except OSError:
            return None

    def monitor(self):
        if self.worker or QApplication.activeModalWidget():
            return
        signature = self.signature()
        if signature is None:
            self.stats.setText("Folder unavailable. Monitoring will retry.")
            self.stamp = None
        elif signature != self.stamp:
            self.auto = True
            self.reload()

    def automation(self):
        w, stack = card("Folder monitor")
        paragraph(stack, str(self.folder))
        paragraph(
            stack,
            "While this campaign is open, check for file changes on a timer. A scheduled --scan can also use these export settings. Keep completed files in the input folder and reports in a separate location.",
        )
        self.every = QComboBox()
        self.every.addItems(WATCH)
        self.every.setCurrentIndex(wf.setting(self.folder, "watch") or 0)
        config = wf.setting(self.folder, "export") or {}
        self.directory = QLineEdit(config.get("directory", ""))
        self.directory.setPlaceholderText("Optional local export folder")
        self.german = QCheckBox("German report headings and summary")
        self.german.setChecked(config.get("de", False))
        row(stack, label("Check for changes"), self.every, None)
        row(stack, self.directory, button("Browse", self.browse_output))
        stack.addWidget(self.german)
        note(
            stack,
            "A saved destination enables a new Excel workbook and HTML for unresolved findings on every scan, including refresh. Reports include identifiers and review notes. Clear the field and save to stop exporting.",
        )
        row(stack, button("Save workflow", self.save_watch, "main"), button("Run now", self.reload), None)
        self.body.addWidget(w)
        w, stack = card("Recent scans  /  UTC")
        rows = wf.recent_runs(self.folder)
        t = table(
            ["UTC", "Files", "Reused", "Errors", "Scored", "Seconds"],
            [[s[k] for k in ("utc", "files", "reused", "errors", "scored", "seconds")] for s in rows],
        )
        t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        stack.addWidget(t)
        paragraph(
            stack,
            "The packaged schedule_scan.ps1 previews a daily Windows job. Registration is optional. No scheduler is required while the app stays open.",
        )
        self.body.addWidget(w)

    def browse_output(self):
        folder = QFileDialog.getExistingDirectory(self, "Choose report folder")
        if folder:
            self.directory.setText(folder)

    def save_watch(self):
        dest = self.directory.text().strip()
        if dest and (not Path(dest).is_dir() or Path(dest).resolve() == self.folder):
            return QMessageBox.warning(
                self, "Output folder", "Choose an existing directory outside the recording folder."
            )
        try:
            wf.save_settings(
                self.folder,
                {
                    "export": dict(directory=str(Path(dest).resolve()) if dest else "", de=self.german.isChecked()),
                    "watch": self.every.currentIndex(),
                },
            )
        except Exception as exc:
            return QMessageBox.warning(self, "Workflow not saved", str(exc))
        self.watch.stop()
        self.set_watch()
        self.stats.setText("Workflow saved   ·   Monitor   /   " + self.every.currentText())

    def investigations(self):
        w, stack = card()
        self.search = QLineEdit(self.query)
        self.search.setPlaceholderText("Search name, file, asset or owner")
        self.filter = QComboBox()
        self.filter.addItems(["All", "Active findings", *wf.STATES, *wf.TYPES, *wf.PRIORITIES])
        self.filter.setCurrentText(self.filter_kind)
        self.review_button = button("Record review", self.record, "main")
        row(stack, self.search, self.filter, self.review_button)
        self.review_rows = table(
            ["Trip", "Finding", "Priority", "Stage", "Owner", "Updated UTC"],
            [
                [
                    it["trip"],
                    it["category"],
                    wf.current(it).get("priority", "Routine"),
                    wf.current(it)["state"],
                    wf.current(it)["owner"] or "—",
                    wf.current(it).get("time", "—"),
                ]
                for it in self.items
            ],
            7,
        )
        self.review_rows.selectRow(self.choice.currentIndex())
        self.review_rows.currentCellChanged.connect(self.select_review)
        self.search.textChanged.connect(self.filter_rows)
        self.filter.currentIndexChanged.connect(self.filter_rows)
        self.match_count = label("", "muted")
        stack.addWidget(self.review_rows)
        stack.addWidget(self.match_count)
        self.body.addWidget(w)
        self.case_details = QVBoxLayout()
        self.body.addLayout(self.case_details)
        self.filter_rows()

    def select_review(self, index, *_):
        if index < 0 or self.worker or self.review_rows.isRowHidden(index):
            return
        self.choice.blockSignals(True)
        self.choice.setCurrentIndex(index)
        self.choice.blockSignals(False)
        self.item = self.items[index]
        self.show_review()

    def show_review(self):
        if self.case_details.count():
            old = self.case_details.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        if not self.review_button.isEnabled():
            return
        i = self.item
        w, stack = card()
        row(
            stack,
            label(i["trip"] + "   /   " + wf.current(i)["state"], "strong", True),
            button("Inspect", lambda: self.go(2)),
            button("Export", lambda: self.go(7)),
        ).setStretch(0, 1)
        paragraph(stack, i["action"], "")
        paragraph(stack, "Case   " + i["id"])
        if not i["history"]:
            note(
                stack,
                "No local review recorded. Choose Record review to assign an owner, add evidence or request a peer check.",
            )
        for e in reversed(i["history"]):
            paragraph(
                stack,
                f"{e['time']}   /   {e['state']}   /   {e['reviewer']} → {e['owner']}   /   {e['priority']}",
                "teal",
            )
            paragraph(stack, e["note"], "")
            if e.get("attachment"):
                paragraph(stack, "Attached   ·   " + e["attachment"])
        self.case_details.addWidget(w)

    def filter_rows(self):
        self.filter_kind = self.filter.currentText()
        self.query = self.search.text()
        matches = []
        self.review_rows.blockSignals(True)
        for idx, it in enumerate(self.items):
            ev = wf.current(it)
            found = self.query.casefold() in " ".join([it["trip"], it["file"], it["asset"], ev["owner"]]).casefold()
            active = wf.active(it)
            visible = found and (
                self.filter_kind in ("All", ev["state"], it["category"], ev.get("priority", "Routine"))
                or bool(active and self.filter_kind == "Active findings")
            )
            self.review_rows.setRowHidden(idx, not visible)
            if visible:
                matches.append(idx)
        self.review_button.setEnabled(bool(matches))
        if matches:
            index = self.choice.currentIndex()
            if index not in matches:
                index = matches[0]
            self.review_rows.selectRow(index)
            self.select_review(index)
        else:
            self.review_rows.clearSelection()
            self.show_review()
        self.review_rows.blockSignals(False)
        self.match_count.setText(f"{len(matches)} matching")

    def output(self):
        i = self.item
        w, stack = card("Engineering handoff")
        paragraph(stack, i["trip"] + "   /   " + i["title"], "strong")
        paragraph(stack, "Case   " + i["id"])
        self.language = QComboBox()
        self.language.addItems(["English", "Deutsch"])
        row(stack, label("Report language"), self.language, None)
        note(
            stack,
            "Exports include file names, input details and reviewer notes. German summaries preserve original evidence and notes in their source language. Attachments stay local.",
        )
        self.body.addWidget(w)
        blocks = []
        for kind, title, desc in [
            ("html", "Offline HTML", "One case with a score chart and review history."),
            ("pdf", "Print-ready PDF", "A printable review packet for the selected case."),
            ("xlsx", "Fleet Excel", "Every trip and every local review, in two sheets."),
            ("csv", "MATLAB inputs", "Reproduce these classifier scores with nox_diagnose.m."),
        ]:
            c, v = card(title)
            paragraph(v, desc)
            btn = button("Export " + kind.upper(), partial(self.export, kind), "main")
            btn.setEnabled(kind != "csv" or bool(i["chart"]))
            v.addWidget(btn)
            blocks.append(c)
        grid(self.body, blocks)
        w, stack = card("Review snapshot")
        paragraph(
            stack,
            "Create a local JSON snapshot for the optional team review service. It contains the case ID, trip label, model version, aggregate findings and no raw sensor streams. Publishing requires a separate authenticated import.",
        )
        row(stack, button("Save snapshot", partial(self.export, "json")), None)
        self.body.addWidget(w)

    def export(self, kind):
        from .exchange import snapshot

        name, _ = QFileDialog.getSaveFileName(
            self,
            "Save export outside the recording folder",
            f"NOxPrint-{self.item['id'][:10]}.{kind}",
            f"{kind.upper()} (*.{kind})",
        )
        if not name:
            return
        path = Path(name)
        if path.suffix.lower() != "." + kind:
            path = Path(name + "." + kind)
        try:
            if path.parent.resolve() == self.folder:
                raise ValueError("Keep exports outside the input folder.")
            if kind == "csv":
                wf.export_features(self.item, path)
            elif kind == "json":
                with path.open("x", encoding="utf-8") as stream:
                    stream.write(snapshot(self.item))
            else:
                reports.save(path, self.items, self.item, self.language.currentIndex() == 1)
            self.stats.setText("Saved   /   " + path.name)
        except Exception as exc:
            QMessageBox.warning(self, "Export failed", str(exc))

    def validation(self):
        s = self.summary
        metrics(
            self.body,
            ("Coverage", f"{s['scored']} / {s['trips']}", "Scored trips"),
            ("Outside range", s["outside"], "Among scored trips"),
            ("Input errors", s["errors"], "Recheck before release"),
        )
        w, stack = card("Frozen screening model")
        paragraph(
            stack,
            f"20 inputs   ·   600 trees   ·   4 classes   ·   73 development trucks   ·   Limits SHA-256 prefix {analyse.LIMITS_MARK}",
        )
        paragraph(
            stack,
            "The classifier and threshold are verified on load. One flagged check opens an alert. Sensor drift, sticking and reduced removal are hypotheses. Training-range checks cover NOx per CO2, temperature and flow.",
        )
        note(
            stack,
            "Historical evaluation scored 47 of 77 EPA runs. Three unchanged runs alerted. With a simulated five-point loss, 35 of 47 alerted. Engine E had a recorded code but no change alert. This is a retrospective evaluation.",
        )
        self.body.addWidget(w)
        w, stack = card("30-minute forecast   /   historical test")
        stack.addWidget(
            table(
                ["Condition", "Model error", "Median error", "Range coverage"],
                [
                    ["Unchanged", "0.210", "0.201", "96.9%"],
                    ["Simulated loss", "0.071", "0.056", "100%"],
                    ["Drift 10 ppm/h", "0.174", "0.202", "100%"],
                    ["Drift 30 ppm/h", "0.228", "0.274", "100%"],
                ],
            )
        )
        paragraph(
            stack,
            "Mean absolute log error weighted equally by truck. Only eight test trucks and 136 eligible forecasts across four conditions. These historical values use different units from the current campaign replay.",
        )
        self.body.addWidget(w)
        self.replay_block(self.items, "Current campaign   /   observed outcomes")
        w, stack = card("Verification boundaries")
        paragraph(
            stack,
            "Review history is locally attributed. Recorded cases require independent confirmation. Neither an alert nor a forecast establishes failure, remaining life, compliance or safe operation. This prototype has no control connection to an engine.",
        )
        if self.item:
            paragraph(stack, "Input SHA-256   " + self.item.get("sha256", "Unavailable"))
            paragraph(stack, "Analysed   " + self.item["analysed"] + "    /    NOxPrint " + wf.VERSION)
        self.body.addWidget(w)
