"""Exercise complete desktop paths and recovery on independent disposable queues."""

import json
import os
from pathlib import Path
import shutil
import time
import zipfile
from unittest.mock import patch

import pandas as pd
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QMessageBox, QFileDialog
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from noxprint import batch, workflow as wf, intelligence as iq, reports, studio
from noxprint.workbench import Workbench, Review


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def logs(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "account"))
    folder = tmp_path / "runs"
    folder.mkdir()
    shutil.copy(wf.DEMO / "Engine B.parquet", folder)
    return folder


def settle(w, app):
    end = time.monotonic() + 90
    while w.worker:
        app.processEvents()
        time.sleep(0.01)
        assert time.monotonic() < end
    app.processEvents()


def test_unreadable_file_with_identity_cannot_crash_history(logs):
    (logs / "bad.csv").write_text("broken")
    valid, bad = wf.scan(logs)[0]
    wf.identity(logs, bad, "T", "2026-01-03", "")
    wf.identity(logs, valid, "T", "2026-01-02", "")
    assert iq.compare(valid, bad) is None
    assert iq.compare(bad, bad) is None


def test_source_film_uses_distributed_path(app, logs, monkeypatch):
    w = studio.Studio(logs)
    settle(w, app)
    with patch.object(studio.QDesktopServices, "openUrl", return_value=True) as show:
        w.movie()
        assert Path(show.call_args.args[0].toLocalFile()) == wf.DEMO.parent / "film" / "NOxPrint-3.0.mp4"
    w.close()


def test_monitor_includes_arrivals_during_scan_and_while_enabling(app, logs):
    wf.setting(logs, "watch", 1)
    base = wf.scan

    def insert_after_snapshot(*args):
        result = base(*args)
        shutil.copy(wf.DEMO / "example.csv", logs)
        return result

    with patch.object(wf, "scan", insert_after_snapshot):
        w = studio.Studio(logs)
        settle(w, app)
    w.monitor()
    settle(w, app)
    assert len(w.items) == 2
    assert w.watch.isActive()
    w.go(5)
    shutil.copy(wf.DEMO / "Engine E.parquet", logs)
    w.save_watch()
    w.monitor()
    settle(w, app)
    assert len(w.items) == 3
    w.close()


def test_monitor_retries_after_error(app, logs):
    wf.setting(logs, "watch", 1)
    w = studio.Studio(logs)
    settle(w, app)
    shutil.copy(wf.DEMO / "example.csv", logs)
    with patch.object(wf, "scan", side_effect=OSError("temporary test failure")):
        w.monitor()
        settle(w, app)
    assert w.watch.isActive() and len(w.items) == 1
    w.monitor()
    settle(w, app)
    assert len(w.items) == 2
    w.close()


def test_classic_excludes_resolved_and_surfaces_automatic_export_failures(app, logs, tmp_path):
    i = wf.scan(logs)[0][0]
    wf.review(logs, i, "Verification pending", "A", "B", "demo")
    wf.review(logs, i, "Resolved", "A", "C", "checked")
    wf.setting(logs, "export", dict(directory=str(tmp_path / "gone"), de=False))
    w = Workbench(logs)
    settle(w, app)
    assert "export failed" in w.stats.text().lower()
    w.filter.setCurrentText("Needs attention")
    assert not w.visible
    w.filter.setCurrentText("Resolved")
    assert len(w.visible) == 1
    w.close()


def test_exploded_view_keeps_control_and_model_together(app, logs):
    from PySide6.QtWidgets import QSlider, QComboBox

    w = studio.Studio(logs)
    settle(w, app)
    w.inspect("sensor")
    controls = w.scroll.widget()
    slide = next(s for s in controls.findChildren(QSlider) if s.accessibleName() == "Assembly separation")
    choices = next(c for c in controls.findChildren(QComboBox) if c.findText("Exploded view") >= 0)
    slide.setValue(7)
    assert choices.currentText() == "Exploded view" and w.view == "assembly"
    slide.setValue(0)
    assert choices.currentText() == "Inline six" and w.view == "engine"
    w.close()


def test_real_review_saved_from_keyboard_selection(app, logs):
    shutil.copy(wf.DEMO / "Engine E.parquet", logs)
    w = studio.Studio(logs)
    w.show()
    settle(w, app)
    w.go(6)
    app.processEvents()
    w.review_rows.setFocus()
    QTest.keyClick(w.review_rows, Qt.Key_Down)
    app.processEvents()
    assert w.item["trip"] == "Engine E"
    evidence = logs.parent / "inspection.txt"
    evidence.write_text("inspected")

    def fill():
        dlg = app.activeModalWidget()
        if not isinstance(dlg, Review):
            if dlg:
                dlg.reject()
            return
        dlg.owner.setText("Shift B")
        dlg.reviewer.setText("Peer")
        dlg.priority.setCurrentText("Urgent")
        dlg.note.setPlainText("Follow up on the next shift")
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(evidence), "")):
            dlg.choose_evidence()
        dlg.save()

    QTimer.singleShot(0, fill)
    with patch.object(QMessageBox, "warning", side_effect=AssertionError):
        w.record()
    saved = wf.scan(logs)[0]
    assert saved[0]["trip"] == "Engine E" and wf.current(saved[0])["attachment"] == evidence.name
    assert not saved[1]["history"]
    w.search.setText("Engine B")
    assert w.item["trip"] == "Engine B" and w.review_button.isEnabled()
    w.search.setText("No matching results")
    with patch.object(studio, "Review") as review:
        w.record()
        review.assert_not_called()
    w.search.clear()
    w.filter.setCurrentText("Urgent")
    assert w.item["trip"] == "Engine E"
    w.close()


def test_unscored_can_render_every_page_and_export_both_languages(app, logs, tmp_path):
    (logs / "empty.csv").write_text("")
    pd.read_parquet(logs / "Engine B.parquet").iloc[:200].to_parquet(logs / "short.parquet")
    w = studio.Studio(logs)
    w.show()
    settle(w, app)
    for i in w.items:
        if i["chart"]:
            continue
        for page in range(9):
            w.open_case(i, page)
            app.processEvents()
        for german in (False, True):
            assert reports.pdf(i, german).startswith(b"%PDF")
            assert i["id"] in reports.html(i, german)
    blank = tmp_path / "empty"
    blank.mkdir()
    w.start(blank)
    settle(w, app)
    for page in range(9):
        w.go(page)
    assert not w.item and not w.choice.isEnabled()
    w.close()


def test_export_controls_and_collision_protection(app, logs, tmp_path):
    w = studio.Studio(logs)
    settle(w, app)
    w.go(7)
    w.language.setCurrentIndex(1)
    for ext in ["csv", "json", "xlsx", "pdf", "html"]:
        path = tmp_path / f"result.{ext}"
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path.with_suffix("")), "")):
            w.export(ext)
            assert path.stat().st_size
            original = path.read_bytes()
            with patch.object(QMessageBox, "warning") as warning:
                w.export(ext)
                warning.assert_called_once()
            assert original == path.read_bytes()
    with (
        patch.object(QFileDialog, "getSaveFileName", return_value=(str(logs / "wrong.csv"), "")),
        patch.object(QMessageBox, "warning") as warning,
    ):
        w.export("csv")
        warning.assert_called_once()
    assert not (logs / "wrong.csv").exists()
    assert json.loads((tmp_path / "result.json").read_bytes())["case_id"] == w.item["id"]
    assert len(pd.read_csv(tmp_path / "result.csv")) == len(w.item["chart"])
    assert "Prüfung" in (tmp_path / "result.html").read_text("utf8")
    with zipfile.ZipFile(tmp_path / "result.xlsx") as book:
        assert book.testzip() is None and b"Flotte" in book.read("xl/workbook.xml")
    assert (tmp_path / "result.pdf").read_bytes().startswith(b"%PDF")
    w.close()


def test_changed_on_disk_without_refresh_rejects_stale_notes(logs):
    item = wf.scan(logs)[0][0]
    shutil.copyfile(wf.DEMO / "Engine E.parquet", logs / item["file"])
    with pytest.raises(ValueError, match="changed"):
        wf.review(logs, item, "Investigating", "A", "B", "wrong case")
    with pytest.raises(ValueError, match="changed"):
        wf.identity(logs, item, "T", "2026-01-02", "")
    assert not wf.scan(logs)[0][0]["history"]


def test_monitor_settings_read_during_active_scan_and_assigned_handoff(logs, tmp_path):
    shutil.copy(wf.DEMO / "example.csv", logs)
    items, summary = wf.scan(logs)
    normal = next(i for i in items if i["category"] == "No alert")
    wf.save_settings(logs, dict(watch=1, export=dict(directory=str(tmp_path), de=False)))
    with wf.database(logs):
        assert wf.setting(logs, "watch") == 1
        assert wf.recent_runs(logs)[0] == summary
    wf.review(logs, normal, "Investigating", "Test", "Peer", "Await inspection", "High")
    path = reports.publish(logs, items, summary)
    assert (path / (normal["id"][:16] + ".html")).exists()
    wf.review(logs, normal, "Reviewed", "Test", "Peer", "Inspection complete")
    path = reports.publish(logs, items, summary)
    assert not (path / (normal["id"][:16] + ".html")).exists()


def test_blender_frames_decode_and_all_views_load(app, logs):
    from PySide6.QtGui import QImage

    atlas = Path(studio.__file__).parent / "atlas"
    w = studio.Studio(logs)
    settle(w, app)
    for view in studio.VIEWS:
        w.inspect(view)
        assert w.atlas.view == view
    for name in [
        *(f"spin{i:02}.jpg" for i in range(36)),
        *(f"lift{i:02}.jpg" for i in range(21)),
        *(v + ".png" for v in studio.VIEWS),
    ]:
        assert not QImage(str(atlas / name)).isNull(), name
    w.close()


def test_csv_dialog_mapping_identity_and_reset_stay_on_selected_file(app, logs):
    shutil.copy(wf.DEMO / "example.csv", logs)
    w = studio.Studio(logs)
    settle(w, app)
    csv = next(it for it in w.items if it["file"] == "example.csv")
    w.open_case(csv, 4)

    def accept_dialog():
        d = app.activeModalWidget()
        if isinstance(d, studio.CsvDialog):
            d.use()
            if d.error.text():
                d.reject()
        elif isinstance(d, studio.Identity):
            d.asset.setText("Demo-7")
            d.service.setText("Filter change")
            d.save()
        elif d:
            d.reject()

    QTimer.singleShot(0, accept_dialog)
    w.mapping()
    settle(w, app)
    assert w.item["file"] == csv["file"] and w.item["id"] != csv["id"]
    assert wf.setting(logs, "mapping:example.csv")
    previous = w.item["id"]
    QTimer.singleShot(0, accept_dialog)
    w.identify()
    w.reload()
    settle(w, app)
    assert w.item["asset"] == "Demo-7" and w.item["id"] == previous
    w.apply_mapping({})
    settle(w, app)
    assert w.item["id"] == csv["id"] and not w.item["asset"]
    w.close()


def test_old_clock_refusal_is_analysed_again_with_its_review(logs):
    path = logs / "Engine B.parquet"
    df = pd.read_parquet(path)
    df = df.drop(index=range(3000, 3040)).reset_index(drop=True)
    df.to_parquet(path)
    first = next(i for i in wf.scan(logs)[0] if i["file"] == path.name)
    assert "40 missing seconds" in first["source"] and first["title"] != "Unable to score"
    assert "40 missing seconds" in batch.check_folder(logs, wf.analyse.load_model()).Note[0]
    with wf.database(logs) as db:
        old = json.dumps([dict(first, title="Unable to score", action=wf.OLD_CLOCK + " Check timestamps.")])
        db.execute("UPDATE files SET payload=? WHERE name=?", (old, path.name))
    again = next(i for i in wf.scan(logs)[0] if i["file"] == path.name)
    assert again["id"] == first["id"] and again["title"] == first["title"]


def test_invalid_clock_cannot_present_false_minutes(app, logs):
    df = pd.read_parquet(logs / "Engine B.parquet")
    df["time_s"] = df["time_s"] * 2
    df.to_parquet(logs / "Engine B.parquet")
    w = studio.Studio(logs)
    settle(w, app)
    assert w.item["title"] == "Unable to score"
    assert "one row per second" in w.item["action"]
    assert not w.item["signals"]
    for page in range(9):
        w.go(page)
    w.close()


def test_nullable_optional_channel_preserves_gap_and_playback_stops(app, logs):
    df = pd.read_parquet(logs / "Engine B.parquet")
    df["dpf_kpa"] = pd.array([pd.NA] * 60 + [1.25] * (len(df) - 60), dtype="Float64")
    df.to_parquet(logs / "Engine B.parquet")
    w = studio.Studio(logs)
    settle(w, app)
    assert w.item["signals"]["dpf_kpa"]["series"][:2] == [None, 1.25]
    w.inspect("engine")
    w.ch.setCurrentIndex(list(w.item["signals"]).index("dpf_kpa"))
    w.timeline.setValue(w.timeline.maximum())
    w.start_play()
    assert w.timeline.value() == 0 and w.play.isActive()
    w.advance()
    assert "1.25" in w.readout.text()
    w.timeline.setValue(w.timeline.maximum())
    w.advance()
    assert not w.play.isActive() and w.transport.text() == "Play"
    w.close()
