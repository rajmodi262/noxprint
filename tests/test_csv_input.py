from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from noxprint import csv_input

HEAD = ["Timestamp", "NOx (ppm)", "CO2 conc (%)", "CO2 flow (g/s)", "Exhaust temp (C)"]


def table(n=600, **change):
    r = np.random.default_rng(0)
    d = {
        "Timestamp": np.arange(n),
        "NOx (ppm)": r.uniform(5, 50, n).round(1),
        "CO2 conc (%)": r.uniform(4, 9, n).round(2),
        "CO2 flow (g/s)": r.uniform(3, 20, n).round(2),
        "Exhaust temp (C)": r.uniform(200, 320, n).round(1),
    }
    return pd.DataFrame({**d, **change}).astype(str)


def convert(t):
    return csv_input.convert(t, csv_input.guess(list(t.columns)))


def test_columns_are_matched_and_values_kept():
    g = csv_input.guess(HEAD)
    assert [g[k][0] for k in csv_input.FIELDS] == HEAD
    t = table()
    d = convert(t)
    assert (
        len(d) == 600 and np.allclose(d.nox_ppm, t["NOx (ppm)"].astype(float)) and (d.cold == (d.exhaust_c < 250)).all()
    )


def test_units_give_the_same_trip():
    t = table()
    v = t.astype(float)
    other = pd.DataFrame(
        {
            HEAD[0]: v[HEAD[0]] * 1000,
            HEAD[1]: v[HEAD[1]],
            HEAD[2]: v[HEAD[2]] * 1e4,
            HEAD[3]: v[HEAD[3]] * 3.6,
            HEAD[4]: v[HEAD[4]] * 1.8 + 32,
        }
    ).astype(str)
    assert np.allclose(
        convert(t),
        csv_input.convert(other, dict(zip(csv_input.FIELDS, zip(HEAD, ["milliseconds", "ppm", "ppm", "kg/h", "°F"])))),
    )


def test_gaps_stay_missing_and_fast_files_are_averaged():
    d = convert(table().drop(index=range(100, 130)))
    assert len(d) == 600 and d.nox_ppm.isna().sum() == 30
    assert len(convert(table(1200, Timestamp=np.arange(1200) / 2))) in (600, 601)


def test_clock_times_may_pass_midnight():
    t = pd.date_range("2024-01-01 23:55", periods=600, freq="s").strftime("%H:%M:%S")
    assert len(convert(table(Timestamp=t))) == 600


@pytest.mark.parametrize(
    "change,words",
    [
        ({"Timestamp": np.arange(600) * 10}, "every 10 seconds"),
        ({"Timestamp": np.arange(600)[::-1]}, "backwards"),
        ({"Timestamp": "hello"}, "does not look like a time"),
        ({"NOx (ppm)": "12,5"}, "not numbers"),
        ({"Exhaust temp (C)": 600}, "°F"),
        ({"CO2 conc (%)": 0.07}, "fraction"),
        ({"CO2 conc (%)": 70000}, "outside"),
        ({"Timestamp": np.r_[np.arange(599), 1e7]}, "48 hours"),
    ],
)
def test_wrong_files_get_a_useful_message(change, words):
    with pytest.raises(csv_input.BadCsv, match=words):
        convert(table(**change))


def test_missing_or_repeated_choice():
    t, g = table(), csv_input.guess(HEAD)
    with pytest.raises(csv_input.BadCsv, match="CO2 mass flow"):
        csv_input.convert(t, {**g, "co2_gs": (None, "g/s")})
    with pytest.raises(csv_input.BadCsv, match="chosen twice"):
        csv_input.convert(t, {**g, "co2_gs": ("NOx (ppm)", "g/s")})


@pytest.mark.parametrize(
    "raw,ok",
    [
        (b"a;b;c;d;e\n1;2;3;4;5\n", True),
        ("\ufeffa\tb\tc\td\te\n1\t2\t3\t4\t5\n".encode(), True),
        ("temp °C,b,c,d,e\n1,2,3,4,5\n".encode("cp1252"), True),
        (b"", False),
        (b"a,b\n1,2\n", False),
        (b"PK\0\0", False),
    ],
)
def test_reading(tmp_path, raw, ok):
    p = tmp_path / "x.csv"
    p.write_bytes(raw)
    if ok:
        assert csv_input.read(p).shape == (1, 5)
    else:
        with pytest.raises(csv_input.BadCsv):
            csv_input.read(p)


def test_decimal_comma_works_with_semicolons_and_empty_columns_are_named(tmp_path):
    t = pd.read_csv(Path(__file__).parents[1] / "samples/example.csv").iloc[:500]
    f = tmp_path / "a.csv"
    t.to_csv(f, sep=";", decimal=",", index=False)
    got = csv_input.read(f)
    assert pd.to_numeric(got[t.columns[1]]).tolist() == t.iloc[:, 1].tolist()
    t.iloc[:0].to_csv(f, index=False)
    with pytest.raises(csv_input.BadCsv, match="no readings"):
        csv_input.read(f)
    t.assign(**{t.columns[1]: None}).to_csv(f, index=False)
    table = csv_input.read(f)
    with pytest.raises(csv_input.BadCsv, match="empty in 100%"):
        csv_input.convert(table, csv_input.guess(list(table.columns)))
