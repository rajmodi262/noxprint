import csv
from pathlib import Path
import sys
import pytest
from noxprint import workflow as wf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import field_trial as trial  # noqa: E402


@pytest.fixture
def sheet(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "sandbox"))
    dest = tmp_path / "trial"
    receipt = trial.prepare(wf.DEMO, dest)
    assert receipt["demo"] and receipt["cases"] == 6
    labels = dest / "reviewer.csv"
    with labels.open() as f:
        rows = list(csv.reader(f))
    assert rows[0] == trial.FIELDS and all(len(r) == 3 and r[1:] == ["", ""] for r in rows[1:])
    for row in rows[1:]:
        row[1] = "unknown"
    return dest / "coordinator.json", labels, receipt["coordinator_sha256"], rows


def test_blind_rehearsal_preserves_unknowns(sheet):
    frozen, labels, digest, rows = sheet
    with labels.open("w", newline="") as f:
        csv.writer(f).writerows(rows)
    result = trial.evaluate(frozen, labels, digest)
    assert result["scope"] == "sample rehearsal" and result["sensitivity_scored"] is None
    assert result["false_alert_rate_scored"] is None and result["counts"]["unknown"]["alert"] == 1
    with pytest.raises(ValueError, match="changed"):
        trial.evaluate(frozen, labels, "bad")


def test_incomplete_duplicate_and_unverified_rejected(sheet):
    frozen, labels, digest, rows = sheet
    for bad in (rows[:-1], rows + [rows[1]], rows[:-1] + [[rows[-1][0], "confirmed_fault", ""]]):
        with labels.open("w", newline="") as f:
            csv.writer(f).writerows(bad)
        with pytest.raises(ValueError):
            trial.evaluate(frozen, labels, digest)


def test_abstentions_excluded_from_rates(tmp_path):
    import json

    frozen = tmp_path / "frozen"
    frozen.write_text(
        json.dumps(
            dict(
                demo=True,
                version="fixture",
                limits="fixture",
                import_errors=1,
                rows=[dict(trial_id=str(i), result=r) for i, r in enumerate(["alert", "quiet", "unscored", "alert"])],
            )
        )
    )
    labels = tmp_path / "labels.csv"
    labels.write_text(
        "trial_id,outcome,evidence_ref\n0,confirmed_fault,A\n1,confirmed_fault,B\n2,confirmed_fault,C\n3,confirmed_control,D\n"
    )
    r = trial.evaluate(frozen, labels, wf.digest(frozen))
    assert r["scored"] == 3 and r["counts"]["confirmed_fault"]["unscored"] == 1
    assert r["sensitivity_scored"] == 0.5 and r["false_alert_rate_scored"] == 1
