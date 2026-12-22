"""Native offline shift review. Exploratory simulations stay in the separate lab."""

from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal, QSize, QByteArray
from PySide6.QtGui import QIcon, QShortcut
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
)

from . import workflow as flow
from .handoff import EXPLAIN, HEADING, PEER, plot
from .reports import html

COLORS = {"Pattern": "#ad480e", "High NOx": "#946500", "No alert": "#06756c", "Data issue": "#a13950"}
STYLE = """
QWidget {font:14px 'Segoe UI';color:#162d42}
QWidget#base,QDialog {background:#eff3f6}
QFrame#top {background:#102134}
QFrame#panel {background:#ffffff;border:1px solid #d9e2e9;border-radius:12px}
QFrame#note {background:#e4f4f1;border-radius:9px}
QLabel {background:transparent}
QLabel#brand {font-size:25px;font-weight:700;color:#ffffff}
QLabel#tag {font-size:12px;font-weight:700;color:#65e1cb;letter-spacing:1px}
QLabel#title {font-size:23px;font-weight:650}
QLabel#strong {font-size:16px;font-weight:600}
QLabel#muted {font-size:13px;color:#4d6479}
QLabel#cap {font-size:12px;font-weight:650;letter-spacing:1px;color:#51667c}
QLabel#number {font-size:21px;font-weight:650;color:#0b5261}
QLineEdit,QPlainTextEdit,QComboBox {background:white;border:1px solid #cbd8e2;border-radius:6px;padding:7px}
QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus {border:1px solid #087c70}
QComboBox QAbstractItemView {background:#fff;selection-background-color:#116f6a;selection-color:white}
QPushButton {font-weight:600;border-radius:6px;border:1px solid #c4d3df;background:#fff;padding:8px 14px}
QPushButton:hover {background:#e4f4f1}
QPushButton#main {background:#08786d;border-color:#08786d;color:white}
QPushButton#main:hover {background:#095f58}
QPushButton#nav {color:#e2edf5;background:#1a324a;border-color:#375069}
QPushButton#nav:hover {background:#2a4661}
QPushButton#accent {background:#64e0c9;border-color:#64e0c9;color:#0a2630}
QPushButton#accent:hover {background:#91f3de}
QPushButton:disabled {color:#94a7b4}
QPushButton:focus {border:2px solid #db8a25;padding:7px 13px}
QListWidget,QScrollArea,QWidget#sheet {border:0;background:transparent;outline:none}
QListWidget::item {border:1px solid transparent;border-bottom:1px solid #e8edf1}
QListWidget::item:hover {background:#f1f6f8;border-radius:7px}
QListWidget::item:selected {background:#e5f5f1;border:1px solid #8ccfc5;border-radius:7px}
QScrollBar:vertical {background:#edf2f6;width:9px}
QScrollBar::handle:vertical {background:#9bafbf;min-height:35px;border-radius:4px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
"""


def label(text="", kind="", wrap=False):
    w = QLabel()
    w.setTextFormat(Qt.PlainText)
    w.setText(text)
    w.setObjectName(kind)
    w.setWordWrap(wrap)
    w.setMinimumWidth(0)
    w.setSizePolicy(QSizePolicy.Ignored if wrap else QSizePolicy.Preferred, QSizePolicy.Preferred)
    return w


def button(text, slot, kind=""):
    w = QPushButton(text)
    w.setObjectName(kind)
    w.setCursor(Qt.PointingHandCursor)
    w.clicked.connect(slot)
    return w


def box(name="", horizontal=False, pad=0, spacing=9):
    w = QFrame()
    w.setObjectName(name)
    layout = (QHBoxLayout if horizontal else QVBoxLayout)(w)
    layout.setContentsMargins(pad, pad, pad, pad)
    layout.setSpacing(spacing)
    return w, layout


def row(layout, *widgets):
    line = QHBoxLayout()
    line.setSpacing(9)
    for widget in widgets:
        if widget is None:
            line.addStretch()
        else:
            line.addWidget(widget)
    layout.addLayout(line)
    return line


class Scan(QThread):
    progress = Signal(int, int)

    def __init__(self, folder):
        super().__init__()
        self.folder = folder
        self.error = None

    def run(self):
        try:
            from .reports import publish

            self.result = flow.scan(self.folder, self.progress.emit)
            self.published = None
            self.export_error = None
            try:
                self.published = publish(self.folder, *self.result)
            except Exception as exc:
                self.export_error = str(exc)
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__


class Review(QDialog):
    def __init__(self, parent, item):
        super().__init__(parent)
        self.item = item
        self.setWindowTitle("Record engineering review")
        self.resize(580, 485)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(10)
        layout.addWidget(label(item["trip"] + "  /  " + item["title"], "strong", True))
        prev = flow.current(item)
        self.state = QComboBox()
        self.state.addItems(flow.STATES)
        self.state.setCurrentText(prev["state"] if item["history"] else "Investigating")
        self.owner = QLineEdit(prev["owner"])
        self.reviewer = QLineEdit()
        for field, desc in [(self.owner, "Action owner"), (self.reviewer, "Reviewer")]:
            field.setPlaceholderText(desc)
            field.setAccessibleName(desc)
            field.setMaxLength(80)
        row(layout, self.state, self.owner, self.reviewer)
        self.priority = QComboBox()
        self.priority.addItems(flow.PRIORITIES)
        self.priority.setCurrentText(prev.get("priority", "Routine"))
        self.evidence = None
        self.attach = button("Attach evidence", self.choose_evidence)
        self.files = QComboBox()
        for entry in item["history"]:
            if "attachment" in entry:
                self.files.addItem(entry["attachment"], entry["hash"])
        row(layout, label("Priority"), self.priority, self.attach, None)
        if self.files.count():
            row(layout, self.files, button("Save a copy", self.copy_evidence))
        self.note = QPlainTextEdit()
        self.note.setPlaceholderText("Record evidence, a decision or an open question for the next shift…")
        layout.addWidget(self.note, 1)
        layout.addWidget(label("History  /  UTC  ·  Latest first", "cap"))
        history = QPlainTextEdit()
        history.setReadOnly(True)
        history.setPlainText(
            "\n\n".join(
                f"{x['time']}   {x['state']}   ·   {x['reviewer']}   →   {x['owner']}\n{x['note']}"
                for x in reversed(item["history"])
            )
            or "No previous decisions."
        )
        layout.addWidget(history, 1)
        layout.addWidget(label("Stored locally. Names and notes will appear in the exported handoff.", "muted", True))
        row(layout, None, button("Cancel", self.reject), button("Save review", self.save, "main"))

    def choose_evidence(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Include evidence in local review history", "", "Evidence (*.pdf *.png *.jpg *.txt *.csv)"
        )
        if path:
            self.evidence = Path(path)
            self.attach.setText(self.evidence.name[:30])

    def copy_evidence(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save a copy", self.files.currentText())
        if path:
            try:
                flow.attachment(self.parent().folder, self.files.currentData(), Path(path))
            except Exception as exc:
                QMessageBox.warning(self, "Could not save", str(exc))

    def save(self):
        try:
            flow.review(
                self.parent().folder,
                self.item,
                self.state.currentText(),
                self.owner.text(),
                self.reviewer.text(),
                self.note.toPlainText(),
                self.priority.currentText(),
                self.evidence,
            )
        except Exception as exc:
            return QMessageBox.warning(self, "Review not saved", str(exc))
        self.accept()


class Workbench(QMainWindow):
    def __init__(self, folder=flow.DEMO):
        super().__init__()
        self.setWindowTitle(f"NOxPrint {flow.VERSION}   |   Aftertreatment review")
        self.setWindowIcon(QIcon(str(Path(__file__).with_name("noxprint.ico"))))
        self.setStyleSheet(STYLE)
        size = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1280, size.width() - 32), min(875, size.height() - 60))
        self.setMinimumSize(865, 540)
        self.folder = None
        self.worker = None
        self.items = []
        self.visible = []
        self.lab = None
        base, layout = box("base", spacing=0)
        self.setCentralWidget(base)
        top, bar = box("top", True, 14, 12)
        bar.setContentsMargins(22, 13, 22, 13)
        bar.addWidget(label("NOxPrint", "brand"))
        bar.addWidget(label("  /   AFTERTREATMENT REVIEW", "tag"))
        bar.addStretch()
        self.demo = button("Demo", lambda: self.start(flow.DEMO), "nav")
        self.refresh = button("Refresh", self.reload, "nav")
        self.open = button("Open folder", self.choose, "accent")
        for b in (button("Engine lab", self.open_lab, "nav"), self.demo, self.refresh, self.open):
            bar.addWidget(b)
        layout.addWidget(top)
        sub = QHBoxLayout()
        sub.setContentsMargins(23, 10, 23, 10)
        self.location = label("Opening queue…", "cap")
        self.location.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.stats = label("", "muted")
        sub.addWidget(self.location, 1)
        sub.addWidget(self.stats)
        layout.addLayout(sub)
        body = QHBoxLayout()
        body.setContentsMargins(18, 0, 18, 2)
        body.setSpacing(14)
        layout.addLayout(body, 1)
        sidebar, left = box("panel", pad=14, spacing=10)
        sidebar.setFixedWidth(296)
        body.addWidget(sidebar)
        self.count = label("", "muted")
        row(left, label("Review queue", "strong"), None, self.count)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Search run, file or owner")
        self.filter = QComboBox()
        self.filter.addItems(["All trips", "Needs attention", *flow.STATES, *flow.TYPES, *flow.PRIORITIES])
        self.queue = QListWidget()
        self.queue.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.queue.setAccessibleName("Trip review queue")
        for w in (self.search, self.filter, self.queue):
            left.addWidget(w)
        self.search.textChanged.connect(self.populate)
        self.filter.currentTextChanged.connect(self.populate)
        self.queue.currentRowChanged.connect(self.select)
        self.empty = label("Scanning recordings…", "strong", True)
        self.empty.setAlignment(Qt.AlignCenter)
        body.addWidget(self.empty, 1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body.addWidget(self.scroll, 1)
        self.scroll.hide()
        sheet, right = box("sheet", spacing=10)
        self.scroll.setWidget(sheet)
        panel, case = box("panel", pad=18, spacing=10)
        right.addWidget(panel)
        self.meta = label("", "cap", True)
        self.title = label("", "title", True)
        self.edit = button("Review", self.record)
        self.export = button("Export handoff", self.share, "main")
        case.addWidget(self.meta)
        row(case, self.title, self.edit, self.export).setStretch(0, 1)
        self.metrics = []
        metrics = QHBoxLayout()
        for name in ("FLAGGED CHECKS", "PEAK SCORE", "NEXT 30 MIN"):
            tile, v = box(spacing=2)
            value, desc = label("", "number"), label("", "muted", True)
            v.addWidget(label(name, "cap"))
            v.addWidget(value)
            v.addWidget(desc)
            v.addStretch()
            self.metrics.append((value, desc))
            metrics.addWidget(tile, 1)
        case.addLayout(metrics)
        action, action_layout = box("note", pad=11, spacing=3)
        self.action = label(wrap=True)
        action_layout.addWidget(label("SUGGESTED CHECK", "cap"))
        action_layout.addWidget(self.action)
        case.addWidget(action)
        self.review_text = label("", "muted", True)
        case.addWidget(self.review_text)
        graph, lines = box("panel", pad=16, spacing=6)
        self.graph = graph
        right.addWidget(graph)
        lines.addWidget(label(HEADING, "strong"))
        self.chart = QSvgWidget()
        self.chart.setFixedHeight(157)
        self.chart.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        lines.addWidget(self.chart)
        self.checks = label("", "muted", True)
        lines.addWidget(self.checks)
        details, v = box("panel", pad=16, spacing=6)
        right.addWidget(details)
        self.matlab = button("MATLAB inputs", self.export_matlab)
        row(v, label("Evidence & data quality", "strong"), None, self.matlab)
        self.detail = label(wrap=True)
        self.peer = label(wrap=True)
        self.source = label("", "muted", True)
        for w in (self.detail, self.peer, self.source):
            v.addWidget(w)
        right.addStretch()
        foot = label("NOxPrint " + flow.VERSION + "    /    " + flow.LIMITS, "muted", True)
        foot.setContentsMargins(22, 6, 18, 9)
        layout.addWidget(foot)
        QShortcut("Ctrl+O", self, activated=self.choose)
        QShortcut("F5", self, activated=self.reload)
        self.start(Path(folder))

    def open_lab(self):
        from .app import best_window

        if not self.lab:
            self.lab = best_window()()
        self.lab.show()
        self.lab.raise_()
        self.lab.activateWindow()

    def choose(self):
        if self.worker:
            return
        folder = QFileDialog.getExistingDirectory(self, "Choose a folder of engine recordings")
        if folder:
            self.start(Path(folder).resolve())

    def reload(self):
        if self.folder and not self.worker:
            self.start(self.folder)

    def start(self, folder):
        if self.worker:
            return
        for widget in (self.open, self.refresh, self.demo, self.edit, self.export, self.matlab):
            widget.setEnabled(False)
        self.stats.setText("Preparing scan…")
        self.worker = Scan(folder)
        self.worker.progress.connect(self.progress)
        self.worker.finished.connect(self.finish)
        self.worker.start()

    def progress(self, i, total):
        self.stats.setText(f"Scanning file {i + 1} of {total}…")

    def finish(self):
        job = self.worker
        self.worker = None
        job.deleteLater()
        for widget in (self.open, self.refresh, self.demo, self.edit, self.export, self.matlab):
            widget.setEnabled(True)
        if job.error:
            self.stats.setText("Scan failed")
            if not self.folder:
                self.empty.setText("No results. Choose another folder.")
                self.location.setText("NO QUEUE")
            return QMessageBox.warning(self, "Scan failed", job.error)
        index = self.queue.currentRow()
        keep = self.visible[index]["id"] if self.folder == job.folder and index >= 0 else None
        if self.folder != job.folder:
            self.search.clear()
            self.filter.setCurrentIndex(0)
        self.folder = job.folder
        self.items, s = job.result
        self.location.setText(
            "DEMO    /    PUBLIC SAMPLES" if self.folder == flow.DEMO else "LOCAL    /    " + self.folder.name
        )
        self.location.setToolTip(str(self.folder))
        self.stats.setText(
            f"{s['files']} files    ·    {s['reused']} reused    ·    {s['errors']} import errors    ·    {s['seconds']:.2f} s    ·    {s['utc'][11:19]} UTC"
        )
        if job.export_error:
            self.stats.setText("Export failed   /   " + job.export_error)
        self.populate(keep=keep)

    def populate(self, *_, keep=None):
        text = self.search.text().strip().casefold()
        kind = self.filter.currentText()
        self.queue.clear()
        self.visible = []
        index = 0
        for item in self.items:
            event = flow.current(item)
            cat, state = item["category"], event["state"]
            if text not in " ".join((item["file"], item["trip"], event["owner"])).casefold():
                continue
            if kind not in ("All trips", cat, state, event.get("priority", "Routine")) and not (
                kind == "Needs attention" and flow.active(item)
            ):
                continue
            if item["id"] == keep:
                index = len(self.visible)
            self.visible.append(item)
            entry = QListWidgetItem()
            entry.setSizeHint(QSize(0, 72))
            entry.setToolTip(item["file"] + "  /  " + item["trip"])
            entry.setData(Qt.AccessibleTextRole, f"{item['trip']} {cat} {state}")
            self.queue.addItem(entry)
            tile, v = box(pad=9, spacing=3)
            name = label(item["trip"], "strong")
            name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            category = label(cat)
            category.setStyleSheet(f"color:{COLORS[cat]};font-weight:600;font-size:13px")
            row(v, name, category).setStretch(0, 1)
            caption = label(state + "   /   " + (event["owner"] or item["file"]), "muted")
            caption.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            v.addWidget(caption)
            self.queue.setItemWidget(entry, tile)
        self.count.setText(f"{len(self.visible)} of {len(self.items)}")
        self.scroll.setVisible(bool(self.visible))
        self.empty.setVisible(not self.visible)
        self.empty.setText(
            "No matching trips. Clear the search or filter."
            if self.items
            else "No recordings here. Choose a folder with CSV, TXT, EPA Excel or NOxPrint Parquet files."
        )
        if self.visible:
            self.queue.setCurrentRow(index)

    def select(self, index):
        if index < 0:
            return
        item = self.visible[index]
        event = flow.current(item)
        self.meta.setText(
            f"{item['trip']}    /    {item['category'].upper()}    /    {event['state'].upper()}    /    {item['id'][:10]}"
        )
        self.title.setText(item["title"])
        self.action.setText(item["action"])
        self.review_text.setVisible(bool(item["history"]))
        self.review_text.setText(
            f"{event['owner']}   ·   {event['reviewer']}   ·   {event.get('time', '')}   /   {event['note'][:150]}"
        )
        data = (
            (item["flags"], "Eligible checks only"),
            (item["peak"], "Screening score only"),
            (item["forecast"], item["interval"]),
        )
        for (value, desc), (number, info) in zip(self.metrics, data):
            value.setText(number)
            desc.setText(info)
        self.matlab.setVisible(bool(item["chart"]))
        self.graph.setVisible(bool(item["chart"]))
        if item["chart"]:
            self.chart.load(QByteArray(plot(item).encode()))
            self.checks.setText(item["checks"] + " " + EXPLAIN)
        self.detail.setText(item["detail"])
        self.detail.setVisible(bool(item["detail"]))
        self.peer.setText(f"{PEER}  ·  {item['peer']}")
        self.source.setText(f"{item['file']}  /  Baseline NOx {item['baseline']}  /  {item['source']}")
        self.scroll.verticalScrollBar().setValue(0)

    def record(self):
        item = self.visible[self.queue.currentRow()]
        if Review(self, item).exec():
            self.items.sort(key=flow.queue_order)
            self.populate(keep=item["id"])

    def export_matlab(self):
        item = self.visible[self.queue.currentRow()]
        name, _ = QFileDialog.getSaveFileName(
            self,
            "Export model inputs outside the input folder",
            f"NOxPrint features-{item['id'][:10]}.csv",
            "CSV (*.csv)",
        )
        if not name:
            return
        target = Path(name)
        if target.suffix.lower() != ".csv":
            target = Path(name + ".csv")
        if target.parent.resolve() == self.folder:
            return QMessageBox.warning(
                self, "Choose a different folder", "Keep derived features separate from recordings."
            )
        try:
            flow.export_features(item, target)
            self.stats.setText("Model inputs saved   /   " + target.name)
        except OSError as exc:
            QMessageBox.warning(self, "Export failed", str(exc))

    def share(self):
        item = self.visible[self.queue.currentRow()]
        name, _ = QFileDialog.getSaveFileName(
            self,
            "Export handoff including file name and review notes",
            f"NOxPrint-{item['id'][:10]}.html",
            "HTML (*.html)",
        )
        if name:
            try:
                target = Path(name)
                if target.suffix.lower() != ".html":
                    target = Path(name + ".html")
                with target.open("x", encoding="utf-8") as f:
                    f.write(html(item))
                self.stats.setText("Handoff saved   /   " + target.name)
            except FileExistsError:
                QMessageBox.warning(
                    self, "Choose another name", "A file already exists there. Export under a new name."
                )
            except OSError as exc:
                QMessageBox.warning(self, "Export failed", str(exc))

    def closeEvent(self, event):
        if self.worker:
            self.stats.setText("Finishing scan. Close when it completes.")
            event.ignore()
        else:
            super().closeEvent(event)
