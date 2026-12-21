"""Window that matches a CSV file's columns to what NOxPrint needs."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from . import csv_input


class CsvDialog(QDialog):
    """Problems are shown here, next to the choices that fix them."""

    def __init__(self, table, name, parent=None):
        super().__init__(parent)
        self.table, self.data, self.pick = table, None, {}
        self.setWindowTitle("Match your columns")
        self.setMinimumWidth(900)
        page = QVBoxLayout(self)
        page.setContentsMargins(24, 20, 24, 20)
        page.setSpacing(12)
        title = QLabel(name)
        title.setObjectName("title")
        title.setTextFormat(Qt.PlainText)
        intro = QLabel(
            "Choose the column and unit for each measurement. The file needs one reading per second and about an hour and a half of warm driving."
        )
        intro.setWordWrap(True)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(3, 1)
        page.addWidget(title)
        page.addWidget(intro)
        page.addLayout(grid)
        guesses = csv_input.guess(list(table.columns))
        for row, (key, (label, units, _, _)) in enumerate(csv_input.FIELDS.items()):
            column, unit, example = QComboBox(), QComboBox(), QLabel()
            example.setObjectName("soft")
            example.setTextFormat(Qt.PlainText)
            column.setMinimumWidth(180)
            unit.setMinimumWidth(230)
            column.setAccessibleName(f"{label} column")
            unit.setAccessibleName(f"{label} unit")
            column.addItem("Choose a column", None)
            for c in table.columns:
                column.addItem(c, c)
            unit.addItems(list(units))
            column.setCurrentIndex(max(0, column.findData(guesses[key][0])))
            unit.setCurrentText(guesses[key][1])
            column.currentIndexChanged.connect(lambda _, c=column, e=example: self.show_example(c, e))
            self.show_example(column, example)
            self.pick[key] = (column, unit)
            for k, w in enumerate((QLabel(label), column, unit, example)):
                grid.addWidget(w, row, k)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setTextFormat(Qt.PlainText)
        self.error.setStyleSheet("color: #ff8a70;")
        page.addWidget(self.error)
        cancel, use = QPushButton("Cancel"), QPushButton("Check this trip")
        use.setDefault(True)
        cancel.clicked.connect(self.reject)
        use.clicked.connect(self.use)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(use)
        page.addLayout(buttons)

    def show_example(self, column, example):
        name = column.currentData()
        example.setText(
            "" if name is None else "First value: " + ", ".join(str(x)[:24] for x in self.table[name].dropna().head(1))
        )

    def use(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.data = csv_input.convert(
                self.table, {k: (c.currentData(), u.currentText()) for k, (c, u) in self.pick.items()}
            )
        except csv_input.BadCsv as e:
            self.error.setText(str(e))
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.accept()
