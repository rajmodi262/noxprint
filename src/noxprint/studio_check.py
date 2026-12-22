"""Opt-in desktop acceptance test. Run with --studio-check NEW_DIRECTORY and an isolated LOCALAPPDATA."""

import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from . import reports


def check(app, window):
    target = Path(sys.argv[sys.argv.index("--studio-check") + 1])
    target.mkdir(parents=True, exist_ok=False)

    def capture(index=0):
        if window.worker:
            QTimer.singleShot(150, capture)
            return
        if window.summary.get("errors", 1) or len(window.items) != 6:
            return app.exit(2)
        if index == 9:
            for de, code in [(False, "EN"), (True, "DE")]:
                for ext in ("html", "pdf", "xlsx"):
                    reports.save(target / f"Review-{code}.{ext}", window.items, window.items[0], de)
            window.close()
            return app.exit(0)
        window.go(index)

        def finish():
            if not window.grab().save(str(target / f"view-{index}.png")):
                return app.exit(3)
            capture(index + 1)

        QTimer.singleShot(310, finish)

    QTimer.singleShot(100, capture)
