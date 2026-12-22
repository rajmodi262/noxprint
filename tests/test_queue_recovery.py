"""Use a separate local profile for every recovery drill."""

import shutil
from pathlib import Path
import sys
import pytest
from noxprint import workflow as wf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import queue_recovery as qr  # noqa: E402


@pytest.fixture
def folders(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "profile"))
    source = tmp_path / "logs"
    recovered = tmp_path / "recovered"
    source.mkdir()
    recovered.mkdir()
    return source, tmp_path / "copy", recovered


def test_restores_review_identity_and_attachment_without_watch_or_export(folders):
    source, bundle, recovered = folders
    for folder in (source, recovered):
        shutil.copy(wf.DEMO / "Engine B.parquet", folder)
    item = wf.scan(source)[0][0]
    evidence = source.parent / "demo.txt"
    evidence.write_text("fixture")
    wf.identity(source, item, "Pilot A", "2026-01-12", "")
    wf.review(source, item, "Investigating", "Owner", "Peer", "Fixture", "High", evidence)
    wf.save_settings(source, {"watch": 1, "export": {"directory": "old"}, "interval": 10})
    report = qr.backup(source, bundle)
    assert qr.verify(bundle) == report and report["counts"]["attachments"] == 1
    qr.restore(bundle, recovered)
    assert wf.setting(recovered, "watch") is None and wf.setting(recovered, "export") is None
    assert wf.setting(recovered, "interval") == 10 and wf.setting(source, "watch") == 1
    restored = wf.scan(recovered)[0][0]
    assert restored["asset"] == "Pilot A" and restored["history"] == item["history"]
    out = source.parent / "recovered.txt"
    wf.attachment(recovered, restored["history"][0]["hash"], out)
    assert out.read_bytes() == evidence.read_bytes()
    with pytest.raises(FileExistsError):
        qr.restore(bundle, recovered)


def test_damage_and_incomplete_backup_refused(folders):
    source, bundle, recovered = folders
    wf.setting(source, "interval", 5)
    qr.backup(source, bundle)
    with (bundle / "queue.sqlite3").open("ab") as dest:
        dest.write(b"changed")
    with pytest.raises(ValueError, match="manifest"):
        qr.restore(bundle, recovered)
    assert not wf.store_path(recovered).exists()
    with pytest.raises(FileExistsError):
        qr.backup(source, bundle)


def test_missing_database_or_invalid_location(folders):
    source, bundle, _ = folders
    with pytest.raises(ValueError, match="No existing"):
        qr.backup(source, bundle)
    with pytest.raises(ValueError, match="outside"):
        qr.backup(source, source / "backup")
    assert not wf.store_path(source).exists()


def test_missing_evidence_refused(folders):
    source, bundle, _ = folders
    with wf.database(source) as db:
        db.execute("""INSERT INTO history VALUES ('example','{"attachment":"a.txt","hash":"gone"}')""")
    with pytest.raises(ValueError, match="Missing evidence"):
        qr.backup(source, bundle)
    assert not (bundle / "manifest.json").exists()
