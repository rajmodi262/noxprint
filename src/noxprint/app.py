"""NOxPrint desktop app."""

import base64
import ctypes
import html
import random
import sys
import tempfile
import time
import traceback
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from PySide6.QtCore import QBuffer, QObject, QPointF, QRectF, QRunnable, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QIcon, QPainter, QPalette, QPen, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSlider,
    QTabWidget,
    QTextBrowser,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from . import analyse, batch, csv_input, listen
from .csv_dialog import CsvDialog
from .workflow import VERSION
from .scene import Drawn, Scene, clock

INK, SOFT, GRID, PAGE, NOW, NORMAL, ALARM, SUN = (
    "#f2f6fa",
    "#b4c2d1",
    "#31405a",
    "#172136",
    "#6db7ff",
    "#9fb0c3",
    "#ff6a4a",
    "#ffc42e",
)
# name, fault, slider range in steps, size of one step, wording. Ranges match the sizes the model was trained on.
FAULTS = [
    ("Nothing", "healthy", None, 0, ""),
    ("Weak catalyst", "less NOx removed", (3, 30), 0.5, "{:g} points lost"),
    ("Drifting sensor", "sensor drift", (5, 60), 1, "{:g} ppm more each hour"),
    ("Stuck sensor", "sensor stuck", None, 0, ""),
]
HELP = """<h2>What this is for</h2><p>A diesel engine makes NOx, the name for two harmful gases (NO and NO2). A catalyst in the exhaust removes most of it, and a sensor after the catalyst measures what is left. NOxPrint learns what is usual for one engine in the first half of a recording, then looks for a lasting change in the second half. It also compares the engine with 146 others at the same exhaust temperature.</p>
<h2>Try it in one minute</h2><p>1. Choose Engine C in the list at the top.<br>2. Press <b>Follow the exhaust</b> and click the catalyst to break it.<br>3. Watch the ridge grow. Red marks an alarm.<br>4. Open <b>Report card</b> to read the result.</p>
<h2>Words</h2><p><b>NOx per CO2</b>: grams of NOx for each kilogram of CO2, so heavy and light driving can be compared.<br><b>Times usual</b>: the reading divided by this engine's own middle value in the first half.<br><b>Points lost</b>: a catalyst that removed 95% and now removes 85% has lost 10 points.<br><b>DEF</b>: the mix of urea and water that the catalyst needs to remove NOx.<br><b>ppm</b>: parts of NOx in a million parts of exhaust gas.<br><b>Drift</b>: the sensor reads a little more each hour.<br><b>Window</b>: a five-minute piece of the trip.<br><b>Check</b>: 30 usable windows over 34 to 45 minutes. A gap between window starts over five minutes restarts the check.<br><b>Print</b>: this engine's NOx pattern, drawn like a fingerprint.<br><b>Forecast</b>: the purple line in Details. The dot is the likely level of the next half hour of driving, and the line is an estimated range.</p>
<h2>Colours and gaps</h2><p>Red marks an alarm. Red stripes mean that the pattern fits a sensor fault, so the reading itself may be wrong. Gaps in a trip are cold driving, filter cleaning or sensor checks. They are not judged.</p>
<h2>Keys</h2><p><b>Tab</b> moves between controls, <b>Space</b> presses a button, <b>F1</b> opens this help, <b>Ctrl+O</b> opens a file or a folder, <b>Ctrl+S</b> saves the report, <b>F11</b> fills the screen and <b>Esc</b> goes back, <b>Page Up</b> and <b>Page Down</b> go through the parts of the ship engine, the <b>arrow keys</b> move a slider or the trip timeline.</p><p>A <b>right click</b> copies the result, keeps a line so that you can compare two engines in Details, or plays the trip as a tone: high means more NOx, rough means an alarm.</p>
<h2>Limits</h2><p>The recordings come from engines in trucks on the road, so ship, train and generator engines need their own test first. The faults that you add are simulated. Engine E has a recorded catalyst code. An alarm means that a pattern fits, not that a part has failed. No alarm does not prove that an engine has no fault. Your files stay on this computer.</p>"""
START_VALUE = {"less NOx removed": 10, "sensor drift": 30}
OWN_DATA = "CSV trial. NOx mass is estimated. Cold operation uses 250 °C. Zero checks and regeneration are unknown."
REAL_FAULT = "Engine E"  # EPA 2014, family BCEXH0912XAQ, test 170
REPLAY_S = 9.5
OPTIONS = """NOxPrint.exe                         open the engineering studio
NOxPrint.exe --classic               open the original review queue
NOxPrint.exe --scan FOLDER           update the local queue (0 success, 2 input errors, 1 failure)
NOxPrint.exe --lab                   open the engine lab
NOxPrint.exe --simple                open the flat view without 3D
NOxPrint.exe --check FOLDER          check every trip without a window and save one table there
NOxPrint.exe --check FILE            the same for one file
   --out FOLDER or TABLE.csv         save the table there instead
NOxPrint.exe --shots FOLDER [FILE]   let the program test itself and save pictures
NOxPrint.exe --help                  show this text

Only a previous NOxPrint table can be replaced. A check also adds one line per trip to "NOxPrint log.txt" beside the table.
It ends with code 0 when the table is saved, otherwise with code 1."""
FOOT = "Student prototype. It supports a technician's check and must not be used for safety or emissions compliance."
TITLES = {
    "less NOx removed": "less NOx being removed",
    "sensor drift": "a drifting NOx sensor",
    "sensor stuck": "a stuck NOx sensor",
}


def words(r):
    """Headline and explanation for a result, with a note when the NOx sensor went silent."""
    head, text = finding(r)
    return head, f"{text}{batch.silence(r)}" + (f" {batch.aside(r)}" if r["status"] != "short" and r["outside"] else "")


def high(r):
    return r.get("peer") is not None and r["peer"] > analyse.PEER_LIMIT


def peer_words(r):
    """The engine beside others at the same exhaust temperature. A simulated fault does not count."""
    if r.get("peer") is None:
        return "There was too little driving at 250 to 300 °C to compare it with other engines."
    return f"At 250 to 300 °C it lets out {r['peer']:.2f} g of NOx per kg of CO2. " + (
        f"That is more than 95% of {analyse.PEERS} other engines (limit {analyse.PEER_LIMIT:.2f})."
        if high(r)
        else f"That is inside the usual range of {analyse.PEERS} other engines (limit {analyse.PEER_LIMIT:.2f})."
    )


def real_words(name):
    return (
        "The bundled Engine E sample has a catalyst code and failed its official NOx test."
        if name == REAL_FAULT
        else ""
    )


def finding(r):
    """Never says an engine is healthy or what the cause is."""
    if r["status"] == "short":
        if r["still"]:
            return f"The {r['still'][0]} never changes", r["why_short"]
        return (
            "Not enough data",
            f"{r['windows']} usable windows. Minimum {r['needed']}. {r['why_short']}",
        )
    if r["status"] == "none":
        if not r["simulated"] and high(r):
            return (
                "No change, but high NOx",
                "The second half matches the first, so nothing changed on the way. Its catalyst may have been weak from the start. Check it, or compare with an older recording of this engine.",
            )
        if r["simulated"]:
            return (
                "Simulated fault not noticed",
                "NOxPrint raised no alarm for this fault. Make it larger or start it earlier to find the point where the alarm comes.",
            )
        return (
            "No unusual pattern found",
            "The second half of the trip matches this engine's own first half. This does not prove that the engine has no fault.",
        )
    found = f"First seen {clock(r['first_h'])} into the recording, in {r['share'] * 100:.0f}% of the eligible checks."
    if r["simulated"] and r["first_h"] < r["fault_h"]:
        found = f"Alarms began at {clock(r['first_h'])}, before the simulated fault started at {clock(r['fault_h'])}."
    elif r["simulated"]:
        found = f"The fault starts at {clock(r['fault_h'])} and the first alarm comes {clock(r['after_fault_h'] - r['fault_h'])} later."
    also = f" It could also be {TITLES[r['second']]}." if r["second"] else ""
    return f"Pattern fits {TITLES[r['kind']]}", f"{found}{also} {r['advice']}"


def reveal(guess, hidden, r):
    """Answer of the guessing game. `guess` and `hidden` are positions in FAULTS; `guess` is None if the person gave up."""
    said = "" if guess is None else f"You said {FAULTS[guess][0].lower()}. "
    if hidden == 0:
        return (
            said
            + "Nothing was hidden. "
            + (
                "NOxPrint still raised an alarm on the real recording."
                if r["status"] == "pattern"
                else "NOxPrint raised no alarm."
            )
        )
    return (
        said
        + f"The hidden fault was a {FAULTS[hidden][0].lower()}. "
        + (
            "NOxPrint raised no alarm."
            if r["status"] != "pattern"
            else "NOxPrint named it correctly."
            if r["kind"] == FAULTS[hidden][1]
            else "NOxPrint was not sure and named it second."
            if r.get("second") == FAULTS[hidden][1]
            else "NOxPrint raised an alarm but named the wrong pattern."
        )
    )


def amount_words(r):
    """All NOx of the recording in grams and in buckets. At room temperature 46 g of NO2 fill 24 litres."""
    litres = r["nox_g"] * 24 / 46
    size = f"{litres / 10:.0f} buckets of 10 litres" if litres >= 20 else f"{max(1, round(litres))} one-litre bottles"
    return f"In the whole recording it let out {r['nox_g']:.0f} g of NOx. As pure gas that fills about {size}."


def ahead_words(r):
    """The forecast in one sentence, or nothing when the trip is too short for one."""
    if not r.get("outlook"):
        return (
            ""
            if r["status"] == "short"
            else "Forecast unavailable. Need 60 recent usable windows ending in the last minute."
        )
    low, middle, high = r["outlook"]
    return f"If nothing changes, the next half hour of driving is likely to read {middle:.1f} times usual (estimated range {low:.1f} to {high:.1f})."


def folder_words(table, name):
    """What a folder check found, in counts that add up."""
    if not len(table):
        return "No file was checked. NOxPrint reads CSV files, EPA workbooks and its own Parquet files."
    n = table.Result.value_counts()
    trips = "1 trip" if len(table) == 1 else f"{len(table)} trips"
    return (
        f"{trips} checked.\n\n"
        + "\n".join(f"{k}: {v}" for k, v in n.items())
        + f"\n\nThe table is saved in the same folder as “{name}”."
    )


def png(picture):
    b = QBuffer()
    b.open(QBuffer.WriteOnly)
    picture.save(b, "PNG")
    return base64.b64encode(bytes(b.data())).decode()


class Chart(QWidget):
    """A small line and dot plot, painted here because Qt Charts is GPL-only."""

    def __init__(self, x_title, y_title):
        super().__init__()
        self.setMinimumHeight(150)
        self.setMouseTracking(True)
        self.titles, self.tip = (x_title, y_title), None
        self.clear()

    def clear(self):
        self.series, self.spans = [], ((0, 1, 1), (0, 1, 1))
        self.update()

    def draw(self, series, x, y, tip):
        self.series, self.spans, self.tip = series, (x, y), tip
        self.update()

    def names(self):
        return list(dict.fromkeys(s[0] for s in self.series))

    def places(self):
        """Legend rows that fit the width, and the plot area under them."""
        f, rows, x = QFontMetricsF(QFont("Bahnschrift", 9)), [[]], 0
        for name in self.names():
            w = f.horizontalAdvance(name) + 24
            if rows[-1] and x + w > self.width() - 16:
                rows.append([])
                x = 0
            rows[-1].append((name, w))
            x += w
        top = 14 + 18 * len(rows)
        return rows, QRectF(56, top, max(self.width() - 72, 1), max(self.height() - top - 52, 1))

    def place(self, area, x, y):
        (x0, x1, _), (y0, y1, _) = self.spans
        return QPointF(
            area.left() + area.width() * (float(x) - x0) / (x1 - x0),
            area.bottom() - area.height() * (float(y) - y0) / (y1 - y0),
        )

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(PAGE))
        rows, area = self.places()
        small = QFont("Bahnschrift", 9)
        p.setFont(small)
        colours = {s[0]: s[3] for s in reversed(self.series)}
        for k, row in enumerate(rows):
            x = (self.width() - sum(w for _, w in row)) / 2
            for name, w in row:
                p.fillRect(QRectF(x, 15 + 18 * k, 7, 7), QColor(colours[name]))
                p.setPen(QColor(INK))
                p.drawText(QRectF(x + 12, 9 + 18 * k, w, 18), Qt.AlignLeft | Qt.AlignVCenter, name)
                x += w
        for n, (lo, hi, step) in enumerate(self.spans):
            for v in np.arange(np.ceil(lo / step - 1e-9), hi / step + 1e-9) * step + 0.0:
                at = self.place(area, *((v, self.spans[1][0]) if n == 0 else (self.spans[0][0], v)))
                p.setPen(QColor(GRID))
                if n == 0:
                    p.drawLine(QPointF(at.x(), area.top()), QPointF(at.x(), area.bottom()))
                else:
                    p.drawLine(QPointF(area.left(), at.y()), QPointF(area.right(), at.y()))
                p.setPen(QColor(SOFT))
                box = QRectF(at.x() - 30, at.y() + 5, 60, 16) if n == 0 else QRectF(at.x() - 40, at.y() - 8, 34, 16)
                p.drawText(box, Qt.AlignCenter if n == 0 else Qt.AlignRight | Qt.AlignVCenter, f"{v:g}")
        p.setPen(QColor("#5b6c86"))
        p.drawLine(area.bottomLeft(), area.bottomRight())
        p.drawLine(area.topLeft(), area.bottomLeft())
        p.setPen(QColor(SOFT))
        p.setFont(QFont("Bahnschrift", 10))
        p.drawText(QRectF(area.left(), self.height() - 28, area.width(), 20), Qt.AlignCenter, self.titles[0])
        p.save()
        p.translate(12, area.center().y())
        p.rotate(-90)
        p.drawText(QRectF(-area.height() / 2 - 30, -10, area.height() + 60, 20), Qt.AlignCenter, self.titles[1])
        p.restore()
        p.setClipRect(area.adjusted(-6, -6, 6, 1))
        for _name, xs, ys, colour, style in self.series:
            if style == "dots":
                p.setPen(QPen(QColor(PAGE), 1))
                p.setBrush(QColor(colour))
                for x, y in zip(xs, ys):
                    if np.isfinite(y):
                        p.drawEllipse(self.place(area, x, y), 4.5, 4.5)
                continue
            pen = QPen(QColor(colour), 2.5 if style == "bold" else 2)
            if style == "dash":
                pen.setStyle(Qt.DashLine)
            p.setPen(pen)
            for part in self.parts(xs, ys):
                p.drawPolyline([self.place(area, x, y) for x, y in zip(*part)])
        p.end()

    def mouseMoveEvent(self, e):
        """Name the nearest reading within 12 pixels."""
        area, at, best = self.places()[1], e.position(), (12, None)
        for name, xs, ys, _, _ in self.series:
            for x, y in zip(xs, ys):
                if np.isfinite(y):
                    d = (self.place(area, x, y) - at).manhattanLength()
                    if d < best[0]:
                        best = d, f"{name}\n{self.tip(QPointF(float(x), float(y)))}"
        if best[1]:
            QToolTip.showText(e.globalPosition().toPoint(), best[1], self)
        else:
            QToolTip.hideText()

    @staticmethod
    def parts(xs, ys):
        """Split a line where data is missing, so a gap is never drawn as a measurement."""
        ok = np.isfinite(ys)
        cut = np.flatnonzero(np.diff(ok.astype(int))) + 1
        return [(x, y) for x, y in zip(np.split(xs, cut), np.split(ys, cut)) if len(x) and np.isfinite(y[0])]

    def png(self):
        if not self.isVisible():
            self.resize(720, 420)  # the Details view may never have been opened
        return png(self.grab())


def animations_on():
    """Follow the Windows setting for people who turn animation off."""
    on = ctypes.c_int(1)
    if sys.platform == "win32":
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)
    return bool(on.value)


class Signals(QObject):
    done = Signal(object)
    step = Signal(int, int)
    failed = Signal(str)


class Job(QRunnable):
    def __init__(self, work):
        super().__init__()
        self.work, self.signals = work, Signals()
        self.setAutoDelete(False)

    def run(self):
        try:
            self.signals.done.emit(self.work())
        except Exception as e:
            self.signals.failed.emit(str(e) or type(e).__name__)


class Window(QMainWindow):
    View, Button, slow = Scene, Drawn, 1  # the 3D window brings its own

    def __init__(self):
        super().__init__()
        self.model, self.trips, self.result, self.jobs, self.busy, self.again = (
            analyse.load_model(),
            [],
            None,
            set(),
            False,
            False,
        )
        self.fault, self.secret, self.guess, self.told = 0, False, None, ""
        self.right, self.asked, self.pinned, self.halt = 0, 0, None, False
        self.setAcceptDrops(True)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(120)
        self.timer.timeout.connect(self.check)
        self.frames, self.last_frame = QTimer(self), 0
        self.frames.setInterval(16)
        self.frames.timeout.connect(self.frame)
        self.lively = self.autoplay = animations_on()
        self.zoom = None
        self.setWindowTitle(f"NOxPrint {VERSION}")
        self.setWindowIcon(QIcon(str(Path(__file__).with_name("noxprint.ico"))))
        self.resize(1240, 800)
        self.setMinimumSize(980, 660)
        self.scene = self.View()
        self.setCentralWidget(self.scene)

        def label(text="", name="", wrap=False):
            return self._label(text, name, wrap, self.scene)

        self.name, self.trip, self.details_button, self.open_button, self.save_button = (
            label("NOxPrint", "name"),
            QComboBox(self.scene),
            *(QPushButton(t, self.scene) for t in ("Details", "Open", "Save report")),
        )
        self.help_button = QPushButton("Help", self.scene)
        self.trip.setAccessibleName("Trip")
        self.details_button.setCheckable(True)
        self.say = QWidget(self.scene)
        self.head, self.detail, self.sim, self.own = (
            label(name="head", wrap=True),
            label(name="detail", wrap=True),
            label(name="sim"),
            label(OWN_DATA, "own", True),
        )
        v = QVBoxLayout(self.say)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        for w in (self.head, self.detail):
            v.addWidget(w)
        v.addWidget(self.sim, 0, Qt.AlignLeft)
        v.addStretch()

        self.play_button, self.fault_buttons, self.hide_button = (
            self.Button("Replay trip"),
            [self.Button(f[0], i) for i, f in enumerate(FAULTS)],
            self.Button("Hide a fault", 4),
        )
        self.time_slider, self.size_slider, self.start_slider = (QSlider(Qt.Horizontal, self.scene) for _ in range(3))
        self.time_slider.setRange(0, 1000)
        self.time_slider.setPageStep(50)
        self.start_slider.setPageStep(15)
        self.time_slider.setAccessibleName("Time in the trip")
        self.size_slider.setAccessibleName("Fault size")
        self.start_slider.setAccessibleName("Fault start")
        self.hide_button.setCheckable(True)
        self.hide_button.setToolTip("NOxPrint hides a fault, or nothing, and you guess what changed")
        for w in (self.play_button, *self.fault_buttons, self.hide_button):
            w.setParent(self.scene)
        for i, w in enumerate(self.fault_buttons):
            w.setCheckable(True)
            w.clicked.connect(lambda _, i=i: self.pick(i))
        self.size_text, self.start_text, self.lab_hint = label(), label(), label(wrap=True)
        self.lab_hint.setAlignment(Qt.AlignTop)
        self.size_part, self.start_part = (self.size_slider, self.size_text), (self.start_slider, self.start_text)
        self.foot = label("Student prototype. Not for safety or emissions use.", "foot", True)
        self.foot.setToolTip(FOOT)

        self.curve, self.line = (
            Chart("Exhaust temperature (°C)", "NOx removed (%)"),
            Chart("Hours into the recording", "NOx (g/kg CO2)"),
        )
        self.curve_note, self.line_note = label(name="soft", wrap=True), label(name="soft", wrap=True)
        self.details = QFrame(self.scene)
        self.details.setObjectName("panel")
        grid = QGridLayout(self.details)
        grid.setContentsMargins(20, 8, 20, 12)
        grid.setSpacing(16)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.details.hide()
        for col, (title, chart, note) in enumerate(
            (
                ("How the catalyst wakes up", self.curve, self.curve_note),
                ("NOx through the trip", self.line, self.line_note),
            )
        ):
            f = QFrame()
            v = QVBoxLayout(f)
            v.setContentsMargins(16, 10, 12, 10)
            v.setSpacing(4)
            v.addWidget(label(title, "title"))
            v.addWidget(chart, 1)
            v.addWidget(note)
            grid.addWidget(f, 0, col)
        self.open_menu = QMenu(self.open_button)
        self.open_menu.addAction("A file…", self.choose_file)
        self.open_menu.addAction("A folder of trips…", self.choose_folder)
        self.open_button.setMenu(self.open_menu)
        self.open_button.clicked.connect(self.stop_folder)  # only without its menu, so only while a folder is checked
        QShortcut("F11", self, self.full_screen)
        QShortcut("Esc", self, lambda: self.isFullScreen() and self.full_screen())
        self.help_button.clicked.connect(self.show_help)
        self.help_button.setShortcut("F1")
        self.open_button.setShortcut("Ctrl+O")
        self.save_button.setShortcut("Ctrl+S")
        self.save_button.clicked.connect(self.choose_report)
        self.details_button.toggled.connect(self.details.setVisible)
        self.play_button.clicked.connect(lambda: self.stop() if self.frames.isActive() else self.play())
        self.hide_button.clicked.connect(self.hide_fault)
        self.time_slider.valueChanged.connect(self.scrub)
        self.time_slider.sliderPressed.connect(self.stop)
        self.scene.part.connect(lambda p: self.pick(1 if p == "catalyst" else 3 if self.fault == 2 else 2))
        self.scene.fault_moved.connect(lambda h: self.start_slider.setValue(round((h - self.scene.r["split_h"]) * 60)))
        self.scene.setFocusPolicy(Qt.ClickFocus)
        self.scene.setFocus()
        self.trip.currentIndexChanged.connect(self.new_trip)
        self.size_slider.valueChanged.connect(self.start)
        self.start_slider.valueChanged.connect(self.start)
        self.extras()
        self.set_fault(0)
        self.add_trips([(p.stem, p, False) for p in sorted((analyse.HOME / "samples").glob("*.parquet"))])

    def extras(self):
        pass

    def place(self):
        """Positions are in the scene's drawing units, so controls and picture grow together."""
        s, wide, top = self.scene.scale, self.scene.wide, self.scene.top
        right = wide - 32
        if self.zoom is None or abs(self.zoom - s) > 0.01:
            self.zoom = s
            self.setStyleSheet(self.style_for(s))

        def put(w, x, y, wd, h):
            return w.setGeometry(round(x * s), round(y * s), round(wd * s), round(h * s))

        put(self.name, 32, 18, 120, 34)
        put(self.say, 32, 60, 850, 225 + top)
        put(self.own, right - 330, 62, 330, 66)
        self.detail.setMaximumWidth(round(720 * s))
        for w, width in (
            (self.help_button, 56),
            (self.save_button, 116),
            (self.open_button, 80),
            (self.details_button, 84),
            (self.trip, 262),
        ):
            right -= width
            put(w, right, 16, width, 36)
            right -= 8
        put(self.play_button, 26, 662 + top, 112, 112)
        for i, w in enumerate(self.fault_buttons):
            put(w, 160 + i * 120, 660 + top, 112, 112)
        put(self.hide_button, 656, 660 + top, 112, 112)
        put(self.time_slider, 156, 775 + top, 616, 20)
        for w, y, h in (
            (self.size_text, 660, 22),
            (self.size_slider, 676, 34),
            (self.start_text, 708, 22),
            (self.start_slider, 724, 34),
            (self.lab_hint, 662, 92),
        ):
            put(w, 796, y + top, min(260, wide - 1062), h)
        put(self.foot, 796, 755 + top, wide - 1044, 42)
        put(self.details, 0, 238, wide, 412 + top)
        self.details.raise_()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self.place)  # after the scene has its new size

    @staticmethod
    def style_for(s):
        def px(n):
            return f"{max(11, round(n * s))}px"

        return f"""
            * {{ font-family: Bahnschrift, 'Segoe UI'; font-size: {px(15)}; color: {INK}; }}
            QLabel#name {{ font-size: {px(21)}; font-weight: 600; }}  QLabel#head {{ font-family: 'Bahnschrift SemiBold SemiCondensed', Bahnschrift; font-size: {px(50)}; font-weight: 600; }}
            QLabel#detail {{ font-size: {px(17)}; }}  QLabel#own {{ font-size: {px(14)}; }}  QLabel#title {{ font-size: {px(17)}; font-weight: 600; }}
            QLabel#soft {{ color: {SOFT}; font-size: {px(13)}; }}  QLabel#foot {{ color: {SOFT}; font-size: {px(12)}; }}
            QLabel#sim {{ background: {SUN}; color: #2b1d00; padding: 4px 10px; font-size: {px(14)}; font-weight: 600; }}
            QDialog, QFrame#panel {{ background: {PAGE}; }}  QFrame#panel {{ border-top: 2px solid #4b6077; }}  QToolTip {{ background: {PAGE}; color: {INK}; border: 1px solid #5b6c86; padding: 4px; }}
            QPushButton {{ background: transparent; border: 0; border-bottom: 2px solid transparent; padding: 4px 6px; }}
            QPushButton:hover {{ border-bottom-color: white; }}  QPushButton:focus {{ border: 2px solid white; border-radius: 4px; padding: 2px 4px; }}
            QPushButton:checked {{ border-bottom: 3px solid {SUN}; }}  QPushButton:disabled {{ color: rgba(255, 255, 255, 130); }}
            QDialog QPushButton {{ background: #2b3b52; border: 1px solid #5b6c86; border-radius: 6px; padding: 8px 16px; }}  QDialog QPushButton:default {{ background: {SUN}; color: #2b1d00; border-color: {SUN}; font-weight: 600; }}
            QDialog QPushButton:focus {{ border: 2px solid white; padding: 7px 15px; }}
            QComboBox {{ background: rgba(12, 20, 40, 150); border: 1px solid rgba(255, 255, 255, 120); border-radius: 6px; padding: 3px 10px; min-height: 20px; }}
            QComboBox:focus {{ border: 2px solid white; padding: 2px 9px; }}
            QComboBox QAbstractItemView {{ background: {PAGE}; selection-background-color: {SUN}; selection-color: #2b1d00; border: 1px solid #5b6c86; }}
            QTabWidget::pane {{ border: 1px solid #5b6c86; }}  QTabBar::tab {{ background: #22304a; padding: 8px 12px; margin-right: 2px; }}  QTabBar::tab:selected {{ background: {SUN}; color: #2b1d00; font-weight: 600; }}  QTabBar::tab:focus {{ border: 2px solid white; }}  QTextBrowser {{ background: {PAGE}; border: 0; padding: 8px; }}
            QMenu {{ background: {PAGE}; border: 1px solid #5b6c86; padding: 4px; }}  QMenu::item {{ padding: 8px 20px; }}  QMenu::item:selected {{ background: {SUN}; color: #2b1d00; }}  QMenu::item:disabled {{ color: #7f8ea3; }}  QPushButton::menu-indicator {{ width: 0; }}
            QSlider {{ background: transparent; }}  QSlider::groove:horizontal {{ height: 4px; background: #6b7d98; border-radius: 2px; }}  QSlider::sub-page:horizontal {{ background: {SUN}; border-radius: 2px; }}
            QSlider::handle:horizontal {{ background: {SUN}; width: 14px; margin: -5px 0; border-radius: 7px; }}  QSlider::handle:horizontal:focus {{ background: white; }}
            QSlider::sub-page:horizontal:disabled, QSlider::handle:horizontal:disabled {{ background: #5c6c80; }}"""

    @staticmethod
    def _label(text, name, wrap, parent):
        label = QLabel(text, parent)
        label.setObjectName(name)
        label.setWordWrap(wrap)
        return label

    def add_trips(self, trips):
        """`trips` holds (name, Parquet path or table, True if it is the person's own file)."""
        self.trip.blockSignals(True)
        first = self.trip.count()
        for t in trips:
            self.trips.append(t)
            self.trip.addItem(t[0])
        self.trip.setCurrentIndex(first)
        self.trip.blockSignals(False)
        self.secret = False
        self.set_fault(0)

    def full_screen(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def contextMenuEvent(self, e):
        self.right_menu().exec(e.globalPos())

    def right_menu(self):
        """What a right click offers."""
        menu = QMenu(self)
        open_ = bool(self.result) and not self.secret and self.save_button.isVisible()
        judged = open_ and self.result["status"] != "short"
        for text, act, on in (
            ("Copy the result as text", self.copy_text, open_),
            ("Save report…", self.choose_report, open_),
            ("Hear this trip", self.hear, judged),
            ("Keep this line for comparison", self.pin, judged),
            ("Forget the kept line", lambda: self.pin(False), self.pinned is not None),
            ("Full screen (F11)", self.full_screen, True),
            ("Help (F1)", self.show_help, True),
        ):
            menu.addAction(text, act).setEnabled(on)
        return menu

    def copy_text(self):
        QApplication.clipboard().setText(f"{self.trip.currentText()}: {self.head.text()}. {self.detail.text()}")

    def hear(self):
        r = self.result
        listen.play(
            np.r_[r["normal_ratio"], r["now_ratio"]] / max(r["normal_median"], 1e-6),
            np.r_[np.zeros(len(r["normal_h"]), bool), np.isin(r["now_h"], r["flag_h"][r["flagged"]])],
        )

    def pin(self, on=True):
        """Keep this trip's line in the chart while another trip is open."""
        r = self.result
        self.pinned = (
            (self.trip.currentText(), np.r_[r["normal_h"], r["now_h"]], np.r_[r["normal_ratio"], r["now_ratio"]])
            if on
            else None
        )
        self.draw_line()

    def new_trip(self, *_):
        """A hidden fault ends with its trip. A chosen fault stays, so engines can be compared."""
        if self.secret:
            self.secret = False
            self.set_fault(0)
        else:
            self.guess = None
            self.start()

    def set_fault(self, i, size=None):
        self.fault, self.guess = i, None
        _, kind, span, _, _ = FAULTS[i]
        if span:
            self.size_slider.blockSignals(True)
            self.size_slider.setRange(*span)
            self.size_slider.setValue(size or START_VALUE[kind])
            self.size_slider.blockSignals(False)
        self.show_controls()
        self.start()

    def show_controls(self):
        _, kind, span, _, _ = FAULTS[self.fault]
        fault = kind != "healthy" and not self.secret
        for i, b in enumerate(self.fault_buttons):
            b.setChecked(i == self.fault and not self.secret)
        for w in self.size_part:
            w.setVisible(fault and span is not None)
        for w in self.start_part:
            w.setVisible(fault)
        self.lab_hint.setVisible(not fault)
        self.hide_button.setText("Show answer" if self.secret else "Hide a fault")
        self.hide_button.setChecked(self.secret)
        self.lab_hint.setText(
            "Watch the trail, then press what you think changed."
            if self.secret
            else "Break a part: press a button, or click the catalyst or sensor on the engine."
        )
        self.sim.setText("A simulated fault may be hidden" if self.secret else "Simulated fault, not a real one")
        self.sim.setVisible(self.secret or kind != "healthy")

    def pick(self, i):
        if not self.secret:
            self.set_fault(i)
        elif self.result:
            self.answer(i)
        else:
            self.show_controls()  # the trip is still being checked

    def hide_fault(self):
        if self.secret:
            return self.answer(None) if self.result else self.show_controls()
        self.secret = True
        i = random.randrange(len(FAULTS))
        _, kind, span, _, _ = FAULTS[i]
        self.details_button.setChecked(False)
        self.start_slider.blockSignals(True)
        self.start_slider.setValue(random.randint(0, self.start_slider.maximum() // 2))
        self.start_slider.blockSignals(False)
        self.set_fault(i, random.randint(START_VALUE[kind], span[1]) if span else None)

    def answer(self, guess):
        self.asked += 1
        self.right += guess == self.fault
        self.told = f"{reveal(guess, self.fault, self.result)} You have {self.right} of {self.asked} right."
        self.secret = False
        self.guess = True
        self.show_controls()
        self.ready(True)
        self.scene.set(secret=False)
        self.stop()
        self.time_slider.setValue(1000)
        self.tell()

    def setting(self):
        """(fault, size, start in minutes after the second half begins)"""
        _, kind, _, step, _ = FAULTS[self.fault]
        return kind, self.size_slider.value() * step, self.start_slider.value()

    def run_job(self, work, done, failed):
        job = Job(work)
        self.jobs.add(job)
        job.signals.done.connect(lambda r: (self.jobs.discard(job), done(r)))
        job.signals.failed.connect(lambda m: (self.jobs.discard(job), failed(m)))
        QThreadPool.globalInstance().start(job)

    def problem(self, message, icon=QMessageBox.Warning):
        box = QMessageBox(icon, "NOxPrint", message, QMessageBox.Ok, self)
        box.setTextFormat(Qt.PlainText)
        box.exec()

    def ready(self, on):
        """Buttons that need a finished result. During the guessing game they would give the answer away."""
        judged = on and self.result["status"] != "short"
        for w in (self.details_button, self.save_button):
            w.setEnabled(on and not self.secret)
        for w in (self.play_button, self.time_slider):
            w.setEnabled(judged)

    def start(self, *_):
        """Wait until the slider rests for a moment, then check."""
        _, kind, _, step, wording = FAULTS[self.fault]
        self.size_text.setText(wording.format(self.size_slider.value() * step))
        self.stop()
        if self.trips:
            self.result = None
            self.ready(False)
            self.timer.start()
            if (
                self.scene.r and self.scene.end and kind != "healthy" and not self.secret
            ):  # the flag follows the mouse while the check runs
                h = self.scene.r["split_h"] + self.start_slider.value() / 60
                self.start_text.setText(f"Starts at {clock(h)}")
                self.scene.set(fault_h=h)

    def play(self):
        if self.time_slider.value() == 1000:
            self.time_slider.setValue(0)
        self.last_frame, self.position, self.warned = time.perf_counter(), self.time_slider.value(), self.scene.alarm()
        self.frames.start()
        self.show_playing(True)

    def stop(self):
        self.frames.stop()
        self.show_playing(False)
        self.scene.set(flash=0)

    def show_playing(self, on):
        self.play_button.running = on
        self.play_button.setText("Pause" if on else "Replay trip")
        self.play_button.update()
        self.scene.set(moving=on)

    def frame(self):
        now = time.perf_counter()
        gone, self.last_frame = now - self.last_frame, now
        self.position += gone / REPLAY_S / self.slow * 1000
        self.scene.flash = max(0, self.scene.flash - gone)
        if self.position >= 1000:
            self.stop()
        self.time_slider.setValue(min(1000, int(self.position)))
        if self.scene.alarm() and not self.warned:
            self.warned, self.scene.flash = True, float(self.lively)  # one red flash when the alarm comes

    def scrub(self, v):
        if self.result and self.scene.end:
            self.position = v
            self.scene.set(t=self.scene.end * v / 1000)
            self.tell()
            self.play_button.progress = v / 1000
            self.play_button.update()

    def tell(self):
        """Headline for the moment shown. The fault pattern is named only at the end, because the full trip decides it."""
        r, t = self.result, self.scene.t
        if r["status"] == "short" or self.time_slider.value() == 1000:
            head, detail = (
                ("What changed, if anything?", "Press your guess below. Then compare it with NOxPrint.")
                if self.secret
                else words(r)
            )
            if self.guess:
                detail = f"{self.told} {detail}"
        elif t < r["split_h"]:
            head, detail = (
                "Learning this engine's usual range",
                "The first half of the trip shows what is usual for this engine.",
            )
        elif not self.secret and (r["flag_h"][r["flagged"]] <= t).any():
            head, detail = "Alarm: unusual pattern", "The full trip decides which fault pattern it fits."
        else:
            head, detail = (
                "Checking against its own first half",
                "A lasting change raises the alarm. A short one does not.",
            )
        self.head.setText(head)
        self.detail.setText(detail)
        self.scene.setAccessibleDescription(f"{head}. {detail}")
        self.trip.setToolTip(self.trip.currentText())
        self.setWindowTitle(f"{self.trip.currentText()} - NOxPrint {VERSION}")

    def check(self):
        if self.busy:
            self.again = True
            return  # only the newest setting matters
        self.busy, (_, source, _), setting = True, self.trips[self.trip.currentIndex()], self.setting()

        def finish(show):
            self.busy = False
            if self.again:
                self.again = False
                self.check()
            elif not self.timer.isActive():
                show()

        self.run_job(
            lambda: analyse.analyse(
                pd.read_parquet(source) if isinstance(source, Path) else source, self.model, *setting
            ),
            lambda r: finish(lambda: self.show_result(r)),
            lambda m: finish(lambda: self.problem(f"This trip could not be checked. {m}")),
        )

    def choose_file(self):
        name, _ = QFileDialog.getOpenFileName(
            self, "Open a file", "", "Your CSV file or EPA workbook (*.csv *.txt *.xlsx)"
        )
        if name:
            self.open_path(name)

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Choose a folder of trips")
        if folder:
            self.check_folder(folder)

    def check_folder(self, folder):
        """Check every file in a folder and save one table next to the files."""
        out = Path(folder) / f"NOxPrint results {datetime.now():%Y-%m-%d %H%M%S}.csv"
        self.halt, signals = False, Signals()
        self.open_button.setMenu(None)
        self.open_button.setToolTip("Stop after this file and save what is done")
        signals.step.connect(lambda i, n: self.open_button.setText(f"Stop {i + 1}/{n}"))

        def step(i, n):
            signals.step.emit(i, n)
            return not self.halt

        def work():
            table = batch.check_folder(folder, self.model, step)
            if len(table):
                batch.save(table, out)
            return table

        def finish(message=None, table=None):
            self.open_button.setMenu(self.open_menu)
            self.open_button.setToolTip("")
            self.open_button.setText("Open")
            if not self.isVisible():
                return  # the window was closed on the way
            if message is None:
                message = ("Stopped before the end.\n\n" if self.halt else "") + folder_words(table, out.name)
            self.problem(message, QMessageBox.Warning if table is None or not len(table) else QMessageBox.Information)

        self.run_job(work, lambda t: finish(None, t), lambda m: finish(f"The folder could not be checked. {m}"))

    def stop_folder(self):
        self.halt = True

    def closeEvent(self, e):
        """A folder check ends after the file it is at."""
        self.halt = True
        listen.stop()
        super().closeEvent(e)

    def help_window(self):
        box, tabs = QDialog(self), QTabWidget()
        box.setWindowTitle(f"NOxPrint {VERSION}")
        box.resize(720, 460)
        for part in HELP.split("<h2>")[1:]:
            title, text = part.split("</h2>")
            page = QTextBrowser()
            page.setHtml(f"<h2>{title}</h2>{text.strip()}")
            page.setAccessibleName(title)
            tabs.addTab(page, title)
        close = QPushButton("Close")
        close.clicked.connect(box.accept)
        v = QVBoxLayout(box)
        v.addWidget(tabs)
        v.addWidget(close, 0, Qt.AlignRight)
        return box

    def show_help(self):
        self.help_window().exec()

    def dragEnterEvent(self, event):
        if self.open_button.menu() and any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        name = next(u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile())
        event.acceptProposedAction()
        QTimer.singleShot(0, lambda: self.open_path(name))  # let the drop finish before a window opens

    def open_path(self, name):
        kind = Path(name).suffix.lower()
        if Path(name).is_dir():
            self.check_folder(name)
        elif kind == ".xlsx":
            self.load_workbook(name)
        elif kind in (".csv", ".txt"):
            self.load_csv(name)
        else:
            self.problem("NOxPrint opens CSV files and EPA .xlsx workbooks. Save your data as CSV and try again.")

    def load_csv(self, name):
        try:
            dialog = CsvDialog(csv_input.read(name), Path(name).name, self)
        except csv_input.BadCsv as e:
            return self.problem(str(e))
        except OSError as e:
            return self.problem(f"The file could not be opened. {e.strerror}.")
        if dialog.exec():
            self.add_trips([(Path(name).stem, dialog.data, True)])

    def load_workbook(self, name):
        from .loader import read_workbook

        controls = (
            self.trip,
            *self.fault_buttons,
            self.hide_button,
            self.size_slider,
            self.start_slider,
            self.open_button,
        )
        self.stop()
        self.ready(False)
        for w in controls:
            w.setEnabled(False)
        self.head.setText("Reading the workbook")
        self.detail.setText("A large workbook can take about a minute.")

        def work():
            # Keep loaded tables in memory. No recording needs a temporary file.
            return [(test.replace("_", " "), table, False) for test, _, table, _ in read_workbook(name)]

        def ready(
            paths=(),
            message="No road test was found in this workbook. Choose an EPA heavy-duty in-use workbook with '1 Hz' sheets.",
        ):
            for w in controls:
                w.setEnabled(True)
            if paths:
                self.add_trips(paths)
            else:
                self.start()
                self.problem(message)

        self.run_job(work, ready, lambda m: ready(message=f"The workbook could not be read. {m}"))

    def sample_note(self):
        name, source, _ = self.trips[self.trip.currentIndex()]
        return real_words(name) if isinstance(source, Path) else ""

    def show_result(self, r):
        self.result = r
        self.ready(True)
        self.own.setVisible(self.trips[self.trip.currentIndex()][2])
        self.scene.show_result(r)
        self.scene.set(secret=self.secret)
        self.time_slider.blockSignals(True)
        self.time_slider.setValue(1000)
        self.time_slider.blockSignals(False)
        self.play_button.progress = 1
        self.play_button.update()
        self.tell()
        for w in (self.size_slider, self.start_slider, self.hide_button):
            w.setEnabled(r["status"] != "short")
        if r["status"] == "short":
            for c in (self.curve, self.line):
                c.clear()
            self.curve_note.setText("")
            self.line_note.setText("")
            return
        self.start_slider.blockSignals(True)
        self.start_slider.setMaximum(r["last_start_min"])
        self.start_slider.blockSignals(False)
        self.start_text.setText(f"Starts at {clock(r['fault_h'])}")
        t = r["temperature"]
        self.curve.draw(
            [
                ("First half", t, r["before"], NORMAL, "line"),
                ("After the fault starts" if r["simulated"] else "Second half", t, r["after"], NOW, "bold"),
            ],
            (75, 425, 50),
            (0, 100, 25),
            lambda p: f"{p.x():.0f} °C: {p.y():.0f}%",
        )
        self.curve_note.setText(
            f"The engine's pre-split cold driving ({r['reference']:.1f} g/kg) stands in for the missing sensor before the catalyst. This is an estimate."
            if r["own_reference"]
            else "No reliable pre-split cold reference was available, so a typical value of 3.7 g/kg is used. Compare the two lines, not the exact percentages."
        )
        self.draw_line()
        self.line_about = f"Each point covers five minutes. Red dots mark alarms. {batch.timing(r)} " + (
            "Cold driving is left out. Filter cleaning and sensor checks are not recognised in your own file and can raise an alarm."
            if self.trips[self.trip.currentIndex()][2]
            else "Gaps are cold driving, filter cleaning and analyser checks."
        )
        self.line_note.setText(
            "\n".join(
                " ".join(t for t in part if t)
                for part in (
                    (self.line_about,),
                    (ahead_words(r), "" if self.secret else r.get("why", "")),
                    (peer_words(r), "" if self.secret else self.sample_note(), batch.aside(r)),
                )
            )
        )
        if self.secret or self.autoplay:
            self.play()
        self.autoplay = False  # only the first trip plays by itself

    def draw_line(self):
        """NOx through the trip, with the kept line of another trip behind it."""
        r = self.result
        hit = np.isin(r["now_h"], r["flag_h"][r["flagged"]])
        x1 = float(r["now_h"][-1])
        top = float(np.nanmax(np.r_[r["normal_ratio"], r["now_ratio"]])) * 1.08
        step = next(s for s in (0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 1e9) if top / s <= 6)

        def gap(h, v):
            return (
                np.insert(h, np.flatnonzero(np.diff(h) > 0.05) + 1, np.nan),
                np.insert(v, np.flatnonzero(np.diff(h) > 0.05) + 1, np.nan),
            )

        s = []
        if self.pinned:
            name, h, v = self.pinned
            x1, top = max(x1, float(h[-1])), max(top, float(np.nanmax(v)) * 1.08)
            step = next(s for s in (0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 1e9) if top / s <= 6)
            s.append((f"Kept: {name}", *gap(h, v), "#4fbf8f", "line"))
        end = float(r["now_h"][-1])
        s += [
            ("First half", *gap(r["normal_h"], r["normal_ratio"]), NORMAL, "line"),
            ("Second half", *gap(r["now_h"], r["now_ratio"]), NOW, "line"),
            ("Usual", np.array([0, x1]), np.array([r["normal_median"]] * 2), INK, "dash"),
        ]
        if hit.any():
            s.append(("Alarm", r["now_h"][hit], r["now_ratio"][hit], ALARM, "dots"))
        if r["simulated"]:
            s.append(("Fault", np.array([r["fault_h"]] * 2), np.array([0, top]), "#ffa51f", "bold"))
        if r["outlook"]:  # a forecast is drawn after the last reading, never over one
            low, middle, high = (v * r["normal_median"] for v in r["outlook"])
            s.append(("Forecast", np.array([end + 0.3] * 2), np.array([low, min(high, top)]), "#b79bff", "bold"))
            s.append(("Forecast", np.array([end + 0.3]), np.array([min(middle, top)]), "#b79bff", "dots"))
            x1 = max(x1, end + 0.5)
        self.line.draw(
            s,
            (0, x1, next(k for k in (0.5, 1, 2, 5, 10, 1e9) if x1 / k <= 10)),
            (0, top, step),
            lambda p: f"{clock(p.x())}: {p.y():.2f} g/kg",
        )

    def choose_report(self):
        name, _ = QFileDialog.getSaveFileName(
            self, "Save report", f"NOxPrint {self.trip.currentText()}.html", "Web page (*.html)"
        )
        if not name:
            return
        try:
            Path(name).write_text(self.report(), encoding="utf-8")
        except OSError as e:
            self.problem(f"The report was not saved. {e.strerror}. Choose another folder.")

    def report(self):
        r, (head, detail) = self.result, words(self.result)
        e = html.escape
        pics = (
            ""
            if r["status"] == "short"
            else f"<img alt='The view of this trip in NOxPrint' src='data:image/png;base64,{png(self.scene.picture())}'>"
            + "".join(
                f"<h2>{t}</h2><img alt='{t}' src='data:image/png;base64,{c.png()}'><p>{e(words_)}</p>"
                for t, c, words_ in (
                    ("How the catalyst wakes up", self.curve, self.curve_note.text()),
                    ("NOx through the trip", self.line, self.line_about),  # the rest stands at the top of the report
                )
            )
        )
        sim = "<p class=s>This report uses a simulated fault, not a real one.</p>" if r.get("simulated") else ""
        own, test = f"<p>{OWN_DATA}</p>" if self.trips[self.trip.currentIndex()][2] else "", FAULTS[self.fault][0]
        if r.get("simulated"):
            test += (
                f", {self.size_text.text()}" if self.size_text.text() else ""
            ) + f", {self.start_text.text().lower()}"
        return f"""<!DOCTYPE html><html lang=en><meta charset=utf-8><title>NOxPrint {e(self.trip.currentText())}</title>
<style>body{{font:16px/1.5 Bahnschrift,'Segoe UI',sans-serif;max-width:760px;margin:40px auto;padding:0 20px;color:#191919}}img{{width:100%}}.s{{background:#fbb315;padding:8px 12px}}</style>
<h1>{e(head)}</h1>{sim}<p>{e(detail)}</p><p>{e(r.get("why", ""))} {e(ahead_words(r))}</p><p>{e(peer_words(r))} {e(self.sample_note())}</p>{own}<p>Trip: {e(self.trip.currentText())}<br>Fault added: {e(test)}<br>Made: {datetime.now():%d %B %Y, %H:%M} with NOxPrint {VERSION}</p>{pics}<p>{FOOT}</p></html>"""


def best_window():
    """The 3D window where the graphics can draw it, otherwise the flat one. `--simple` asks for the flat one."""
    if "--simple" in sys.argv:
        return Window
    from .app3d import Window3D, steady, works

    steady()
    return Window3D if works() else Window


def report_crash(kind, error, trace):
    """A packaged program has no console, so an unexpected error is written down and shown."""
    log = Path(tempfile.gettempdir()) / "NOxPrint error.txt"
    try:
        log.write_text(
            f"NOxPrint {VERSION}, {datetime.now():%Y-%m-%d %H:%M}\n"
            + "".join(traceback.format_exception(kind, error, trace)),
            encoding="utf-8",
        )
    except OSError:
        pass
    if "--shots" in sys.argv or "--studio-check" in sys.argv:
        if sys.stderr:
            traceback.print_exception(kind, error, trace)
        if QApplication.instance():
            QApplication.exit(3)
        return
    if QApplication.instance() and not QApplication.activeModalWidget():
        QMessageBox.critical(
            None,
            "NOxPrint",
            f"Something unexpected went wrong. Open the trip again. If it happens again, send this file to the person who gave you NOxPrint:\n{log}",
        )


def main():
    if "--help" in sys.argv or "/?" in sys.argv:
        if sys.stdout:
            return print(OPTIONS)
        app = QApplication(sys.argv)  # the packaged program has no console
        return QMessageBox.information(None, f"NOxPrint {VERSION}", OPTIONS)
    if "--scan" in sys.argv:
        from .workflow import command

        sys.exit(command(sys.argv[1:]))
    if "--check" in sys.argv:  # for a scheduled task: no window, one table in the folder
        folder = Path((sys.argv + [""])[sys.argv.index("--check") + 1] or "?")
        if not folder.exists():
            sys.exit(
                "Give a folder or a file that exists, for example: NOxPrint.exe --check C:\\trips"
            )  # exit code 1 for the scheduler
        out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv[:-1] else None
        if out and out.suffix.lower() != ".csv" and not out.is_dir():
            sys.exit("Give --out a folder that exists or a name that ends with .csv")
        if "--out" in sys.argv and out is None:
            sys.exit("Give --out an existing folder or a CSV name.")
        if not out or out.is_dir():
            out = (out or (folder.parent if folder.is_file() else folder)) / (
                f"NOxPrint results {datetime.now():%Y-%m-%d %H%M%S}.csv"
            )
        try:
            batch.validate_output(folder, out)
            table = batch.check_folder(folder, analyse.load_model())
            if table.empty:
                sys.exit("No input recordings found. Check the folder or file.")
            batch.save(table, out)
            batch.log(table, out.with_name("NOxPrint log.txt"), VERSION)
        except (OSError, ValueError) as error:
            sys.exit(str(error))
        if sys.stdout:
            sys.stdout.reconfigure(errors="replace")  # a console may not know every letter of a file name
            print(table[["File", "Trip", "Result", "Pattern"]].to_string(index=False))
        return
    for flag in ("--shots", "--studio-check"):
        if flag in sys.argv:
            args = sys.argv[sys.argv.index(flag) + 1:]
            if not args or not args[0].strip() or args[0].startswith("--"):
                sys.exit(2)
    if "--studio-check" in sys.argv and any(x in sys.argv for x in ("--classic", "--simple", "--lab", "--shots")):
        sys.exit(2)
    sys.excepthook = report_crash
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    colours = app.palette()
    colours.setColor(QPalette.Highlight, QColor(SUN))
    colours.setColor(QPalette.Accent, QColor(SUN))
    app.setPalette(colours)  # red is kept for alarms
    if any(arg in sys.argv for arg in ("--lab", "--simple", "--shots")):
        Best = best_window()
    elif "--classic" in sys.argv:
        from .workbench import Workbench

        Best = Workbench
    else:
        from .studio import Studio

        Best = Studio
    if "--shots" in sys.argv:
        from .self_check import run

        k = sys.argv.index("--shots")
        return run(app, Best(), Path(sys.argv[k + 1]), sys.argv[k + 2 :])
    w = Best()
    if "--studio-check" in sys.argv:
        w.auto = True
        w.setAttribute(Qt.WA_ShowWithoutActivating)
    w.show()
    if "--studio-check" in sys.argv and hasattr(w,"go"):
        from .studio_check import check

        check(app,w)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
