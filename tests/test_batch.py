import os
import shutil
import subprocess
import sys

import pandas as pd
import pytest

from noxprint import analyse, batch


@pytest.fixture(scope="module")
def table(tmp_path_factory):
    d = tmp_path_factory.mktemp("trips")
    shutil.copy(analyse.HOME / "samples/Engine A.parquet", d)
    shutil.copy(analyse.HOME / "samples/example.csv", d)
    (d / "broken.csv").write_text("a,b\n1,2\n")
    (d / "damaged.xlsx").write_bytes(b"not a workbook")
    (d / "notes.docx").write_bytes(b"x")
    return d, batch.check_folder(d, analyse.load_model())


def test_every_trip_gets_one_row_and_bad_files_do_not_stop_the_rest(table):
    t = table[1].set_index("File").Result
    assert dict(t) == {
        "Engine A.parquet": "No unusual pattern found",
        "broken.csv": "Could not be read",
        "damaged.xlsx": "Could not be read",
        "example.csv": "No unusual pattern found",
    }
    assert "five" in table[1].set_index("File").Note["broken.csv"]


def test_saved_table_reads_back_and_is_not_checked_again(table):
    d, t = table
    batch.save(t, d / "NOxPrint results 1.csv")
    assert len(pd.read_csv(d / "NOxPrint results 1.csv")) == len(t) == len(batch.check_folder(d, analyse.load_model()))


def test_a_file_name_cannot_become_a_formula():
    assert batch.safe("=1+1.csv") == "'=1+1.csv" and batch.safe("Engine A") == "Engine A" and batch.safe(-1.5) == -1.5


def test_empty_folder(tmp_path):
    assert not len(batch.check_folder(tmp_path, None))


def test_a_changed_model_file_is_refused(tmp_path, monkeypatch):
    shutil.copytree(analyse.HOME / "models", tmp_path / "models")
    f = tmp_path / "models/noxprint.joblib"
    f.write_bytes(f.read_bytes() + b"x")
    monkeypatch.setattr(analyse, "HOME", tmp_path)
    with pytest.raises(RuntimeError, match="not the tested ones"):
        analyse.load_model()


def test_a_sensor_that_goes_silent_is_reported():
    from noxprint.app import words

    d, m = pd.read_parquet(analyse.HOME / "samples/Engine A.parquet"), analyse.load_model()
    assert "no NOx reading" not in words(analyse.analyse(d, m))[1]
    d.loc[len(d) - 3 * 3600 :, ["nox_ppm", "nox_gs"]] = float("nan")
    r = analyse.analyse(d, m)
    assert "no NOx reading in the last 3.0 hours" in words(r)[1] and "no NOx reading" in batch.row("a", "b", r, "")[-1]


def test_a_wrong_folder_ends_a_scheduled_task_with_an_error(monkeypatch):
    from noxprint import app

    for extra in ([], ["no such folder"]):
        monkeypatch.setattr("sys.argv", ["NOxPrint", "--check", *extra])
        with pytest.raises(SystemExit) as e:
            app.main()
        assert "a file that exists" in str(e.value)


def test_an_empty_file_is_called_empty(tmp_path):
    from noxprint import csv_input

    (tmp_path / "e.csv").write_bytes(b"\n")
    with pytest.raises(csv_input.BadCsv, match="empty"):
        csv_input.read(tmp_path / "e.csv")


def test_a_sensor_that_is_dead_all_trip_is_not_called_normal(tmp_path):
    from noxprint.app import words

    d, m = pd.read_parquet(analyse.HOME / "samples/Engine A.parquet"), analyse.load_model()
    for value in (0.0, 12.0):
        r = analyse.analyse(d.assign(nox_ppm=d.nox_ppm * 0 + value), m)
        assert words(r)[0] == "The NOx reading never changes" and r["peer"] is None
        assert batch.row("a", "b", r, "")[2] == "The NOx reading never changes"
    assert analyse.frozen_at(d) is None


def test_a_single_file_can_be_checked_and_a_foreign_parquet_is_named(tmp_path):
    f = tmp_path / "x.parquet"
    pd.DataFrame({"a": [1]}).to_parquet(f)
    t = batch.check_folder(f, None)
    assert len(t) == 1 and "not made by NOxPrint" in t.Note[0]


def test_check_without_a_window_survives_any_file_name(tmp_path):
    shutil.copy(analyse.HOME / "samples/example.csv", tmp_path / "Fahrt 🚚 ü.csv")
    run = subprocess.run(
        [sys.executable, "-c", "from noxprint.app import main; main()", "--check", str(tmp_path)],
        env={**os.environ, "PYTHONPATH": str(analyse.HOME / "src"), "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"},
        capture_output=True,
    )
    assert run.returncode == 0, run.stderr
    assert "🚚" in next(tmp_path.glob("NOxPrint results*.csv")).read_text(encoding="utf-8-sig")
    assert "🚚" in (tmp_path / "NOxPrint log.txt").read_text(encoding="utf-8")


def test_a_dead_or_flickering_sensor_is_refused_by_name():
    d, m = pd.read_parquet(analyse.HOME / "samples/Engine A.parquet"), analyse.load_model()
    flicker = d.nox_ppm * 0 + 12 + pd.Series(range(len(d))) % 3
    for bad, name in ((d.assign(nox_ppm=flicker), "NOx reading"), (d.assign(exhaust_c=300.0), "exhaust temperature"), (d.assign(co2_gs=8.0), "CO2 flow")):  # fmt: skip
        r = analyse.analyse(bad, m)
        assert r["status"] == "short" and r["still"][0] == name
        assert batch.row("a", "b", r, "")[2] == f"The {name} never changes"


def test_a_lower_level_and_an_unknown_kind_of_engine_are_mentioned():
    d, m = pd.read_parquet(analyse.HOME / "samples/Engine A.parquet"), analyse.load_model()
    r = analyse.analyse(d, m)
    assert r["nox_g"] > 0 and batch.aside({**r, "lower": 1, "outside": []}) == ""
    assert "A repair can do that" in batch.aside({**r, "status": "none", "lower": 0.3, "outside": []})
    big = analyse.analyse(d.assign(co2_gs=d.co2_gs * 40, nox_gs=d.nox_gs * 40), m)
    assert big["outside"] == ["CO2 flow"] and "trust this result less" in batch.row("a", "b", big, "")[-1]


def test_changed_limits_are_refused(tmp_path, monkeypatch):
    shutil.copytree(analyse.HOME / "models", tmp_path / "models")
    f = tmp_path / "models/frozen.json"
    f.write_text(f.read_text().replace("0.936", "0.836"))
    monkeypatch.setattr(analyse, "HOME", tmp_path)
    with pytest.raises(RuntimeError, match="not the tested ones"):
        analyse.load_model()


def test_files_are_sorted_by_number_and_a_check_can_be_stopped(tmp_path):
    for n in (10, 2, 1):
        (tmp_path / f"trip{n}.csv").write_text("x")
    assert list(batch.check_folder(tmp_path, None).File) == ["trip1.csv", "trip2.csv", "trip10.csv"]
    assert len(batch.check_folder(tmp_path, None, lambda i, n: i < 1)) == 1


def test_the_table_can_go_to_another_place(tmp_path, monkeypatch):
    from noxprint import app

    shutil.copy(analyse.HOME / "samples/example.csv", tmp_path)
    out = tmp_path / "other.csv"
    monkeypatch.setattr("sys.argv", ["NOxPrint", "--check", str(tmp_path), "--out", str(out)])
    app.main()
    assert out.exists() and (tmp_path / "NOxPrint log.txt").read_text().count("\n") == 2
    monkeypatch.setattr("sys.argv", ["NOxPrint", "--check", str(tmp_path), "--out", str(tmp_path / "no such")])
    with pytest.raises(SystemExit, match="folder that exists"):
        app.main()


def test_a_german_excel_gets_semicolons(tmp_path, monkeypatch):
    monkeypatch.setattr(batch, "excel_style", lambda: {"sep": ";", "decimal": ","})
    batch.save(pd.DataFrame({"a": [1.5], "b": ["x"]}), tmp_path / "t.csv")
    assert "1,5;x" in (tmp_path / "t.csv").read_text(encoding="utf-8-sig")
