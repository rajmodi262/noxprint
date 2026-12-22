"""Fills the PostgreSQL database that the Power BI report reads. Run: python powerbi/database.py --rebuild   It asks for the password of the PostgreSQL user.
Needs a running PostgreSQL server. PGHOST, PGPORT and PGUSER change the server and the user (localhost, 5432, postgres)."""

import csv
import getpass
import os
import re
import textwrap
from pathlib import Path
import psycopg2
from psycopg2 import sql

HERE = Path(__file__).resolve().parent
NAME = "noxprint"


def require_rebuild():
    """Only a deliberate rebuild may replace schemas or regenerate the reports."""
    import argparse

    parser = argparse.ArgumentParser(description="Rebuild the dedicated NOxPrint database.")
    parser.add_argument(
        "--rebuild",
        action="store_true",
        required=True,
        help="Replace the raw, clean and report schemas in noxprint, including dependent objects.",
    )
    parser.parse_args()


def connect():
    """Opens the database and creates it the first time."""
    where = dict(
        host=os.getenv("PGHOST", "localhost"), port=os.getenv("PGPORT", "5432"), user=os.getenv("PGUSER", "postgres")
    )
    try:
        con = psycopg2.connect(dbname="postgres", **where)
    except psycopg2.OperationalError as e:
        if "password" not in str(e):
            raise SystemExit(f"PostgreSQL does not answer at {where['host']}:{where['port']}.\n{e}")
        where["password"] = getpass.getpass(f"Password of the PostgreSQL user {where['user']}: ")
        con = psycopg2.connect(dbname="postgres", **where)
    con.autocommit = True
    with con.cursor() as c:
        c.execute("SELECT 1 FROM pg_database WHERE datname = %s", [NAME])
        if not c.fetchone():
            c.execute(sql.SQL("CREATE DATABASE {} ENCODING 'UTF8' TEMPLATE template0").format(sql.Identifier(NAME)))
    con.close()
    con = psycopg2.connect(dbname=NAME, **where)
    con.set_client_encoding("UTF8")
    return con


def load_raw(c, file):
    """One file becomes one table, every column as text. Cleaning is the job of the SQL files."""
    with open(file, encoding="utf8", newline="") as f:
        names = next(csv.reader(f))
        f.seek(0)
        table = sql.Identifier("raw", file.stem)
        c.execute(sql.SQL("DROP TABLE IF EXISTS {} CASCADE").format(table))
        c.execute(
            sql.SQL("CREATE TABLE {} (line bigserial PRIMARY KEY, {})").format(
                table, sql.SQL(", ").join(sql.SQL("{} text").format(sql.Identifier(n)) for n in names)
            )
        )
        columns = sql.SQL(", ").join(map(sql.Identifier, names))
        c.copy_expert(sql.SQL("COPY {} ({}) FROM STDIN (FORMAT csv, HEADER)").format(table, columns), f)


def run(c, name):
    c.execute((HERE / "sql" / name).read_text(encoding="utf8"))


def clean(c):
    c.execute(
        "DROP SCHEMA IF EXISTS report CASCADE; DROP SCHEMA IF EXISTS clean CASCADE; DROP SCHEMA IF EXISTS raw CASCADE; CREATE SCHEMA raw; CREATE SCHEMA clean; CREATE SCHEMA report"
    )
    for f in sorted((HERE / "raw").glob("*.csv")):
        load_raw(c, f)
    run(c, "1_clean.sql")


def safe(t):
    """Text that may stand in a drawing."""
    return t.replace("&", "&amp;").replace("<", "&lt;").replace("%", "%25").replace("#", "%23").replace(" ", "\u00a0")


ASKS = {"Ship engine": 11, "Injector": 20, "Exhaust": 8, "Faults": 15, "Truck fleet": 22, "mtu engines": 18, "Engine queue": 23, "Group rates": 24}


def coloured(query, wide):
    """The lines of a query, wrapped, with SQL words in blue and texts in amber."""
    blue, amber = "%23F3BF4C", "%23E8A87C"
    words = r"('[^']*')|\b(SELECT|FROM|WHERE|GROUP BY|ORDER BY|PARTITION BY|HAVING|LEFT JOIN|JOIN|USING|ON|WITH|AS|CASE|WHEN|THEN|ELSE|END|AND|OR|NOT|NULL|IS|IN|LIKE|BETWEEN|OVER|FILTER|DESC|LIMIT|UNION ALL|DISTINCT|ARRAY)\b"

    def hue(m):
        return f"\1{amber if m[1] else blue}\2{m[0]}\3"

    code = [
        safe(re.sub(words, hue, part)).replace(safe(f"\1{amber}"), f"\1{amber}").replace(safe(f"\1{blue}"), f"\1{blue}")
        for line in query.splitlines()
        for part in textwrap.wrap(line, wide, subsequent_indent="    ", break_long_words=False)
    ]
    return [c.replace("\1", "<tspan fill='").replace("\2", "'>").replace("\3", "</tspan>") for c in code]


def large(query, answer):
    """The same for the report to present: 848 x 290, letters as large as the text allows."""
    rows, best = answer.splitlines(), (0, [], 0)
    cells = [re.split(r"\s{2,}", r.strip()) for r in rows]
    cols = [max(len(c[i]) if i < len(c) else 0 for c in cells) for i in range(len(cells[0]))]
    for wide in range(64, 112, 4):
        code = coloured(query, wide)
        size = min(
            16.5, 812 / (0.55 * wide), 812 / (0.55 * max(map(len, rows))), 258 / (1.3 * (len(code) + len(rows) + 0.6))
        )
        best = max(best, (size, code, len(code)), key=lambda b: b[0])
    size, code, n = best

    def line(i, t, c, gap=0):
        return f"<text x='18' y='{26 + gap + 1.3 * size * i:.1f}' font-size='{size:.1f}' fill='{c}'>{t}</text>"

    down, step = 26 + 1.3 * size * (n - 0.5), 0.56 * size

    def cell(i, row, ink):  # one row of the answer: every column ends at the same place
        y, right, out = 26 + 0.6 * size + 1.3 * size * i, 18, ""
        for k, v in enumerate(row):
            right += step * (cols[k] + 2)
            out += f"<text x='{right - step * 2:.1f}' y='{y:.1f}' font-size='{size:.1f}' fill='{ink}' text-anchor='end'>{safe(v)}</text>"
        return out

    return (
        "".join(line(i, c, "%23eaf2f6") for i, c in enumerate(code))
        + f"<path d='M18 {down:.1f}H830' stroke='%234B4650'/>"
        + "".join(cell(n + i, c, "%23BDB8C2" if i == 0 else "%23ffffff") for i, c in enumerate(cells))
    )


def picture(query, answer):
    """The SQL and its answer as one drawing for the SQL page of the report."""
    ink, grey = "%23eaf2f6", "%238ea3af"
    code = coloured(query, 104)
    rows = answer.splitlines()
    if len(rows) > 14:
        rows = rows[:13] + [f"and {len(rows) - 13} more rows"]
    size = min(12, 688 / (0.55 * max(map(len, rows))))

    def text(y, t, c, z):
        return f"<text x='16' y='{y}' font-size='{z:.1f}' fill='{c}'>{t}</text>"

    down = 24 + 17 * len(code)
    return (
        f"<rect width='720' height='{down}' rx='6' fill='%23050b10'/>"
        + "".join(text(25 + 17 * i, c, ink, 11.8) for i, c in enumerate(code))
        + "".join(text(down + 30 + 18 * i, safe(r), grey if i == 0 else ink, size) for i, r in enumerate(rows))
    )


def as_text(names, rows):
    cells = [list(names)] + [["" if v is None else str(v) for v in r] for r in rows]
    wide = [max(len(r[i]) for r in cells) for i in range(len(names))]
    return "\n".join("  ".join(v.rjust(w) for v, w in zip(r, wide)) for r in cells)


def report(c):
    """The views, then every question with its SQL and its answer, so that the report can show them."""
    run(c, "2_report.sql")
    c.execute("SET search_path = report, clean, public")
    c.execute("CREATE TABLE report.questions (no int PRIMARY KEY, question text, drawing text)")
    c.execute("CREATE TABLE report.asks (page text PRIMARY KEY, no int, picture text)")  # the query behind each page
    out = []
    for block in re.split(r"\n(?=-- \d+\. )", (HERE / "sql/3_questions.sql").read_text(encoding="utf8"))[1:]:
        title, query = block.split("\n", 1)
        no, question = re.match(r"-- (\d+)\. (.*)", title).groups()
        c.execute(query)
        answer = as_text([d.name for d in c.description], c.fetchall())
        c.execute(
            "INSERT INTO report.questions VALUES (%s, %s, %s)",
            [no, f"{int(no):02}. {question}", picture(query.strip(), answer)],
        )
        for page in (k for k, v in ASKS.items() if v == int(no)):
            c.execute("INSERT INTO report.asks VALUES (%s, %s, %s)", [page, no, large(query.strip(), answer)])
        out.append(f"{no}. {question}\n{answer}")
    (HERE / "answers.txt").write_text("\n\n".join(out) + "\n", encoding="utf8")
    return out


if __name__ == "__main__":
    require_rebuild()
    con = connect()
    with con, con.cursor() as c:  # all or nothing: a mistake leaves the old database as it was
        clean(c)
        answers = report(c)
        c.execute("SELECT COUNT(*) FROM information_schema.views WHERE table_schema = 'report'")
        print(f"Database {NAME} is ready: {c.fetchone()[0]} views, {len(answers)} questions answered.")
    server = f"{con.info.host}:{con.info.port}"
    con.close()
    model = HERE / "NOxPrint.SemanticModel/definition/expressions.tmdl"
    config = model if model.exists() else HERE / "expressions.template"
    text = re.sub(r'(expression Source = )"\w+"', r'\1"Database"', config.read_text(encoding="utf8"))
    model.write_text(re.sub(r'(expression Server = )"[^"]+"', rf'\1"{server}"', text), encoding="utf8")
    print("The Power BI report now reads this database. Open NOxPrint.pbip and press Refresh.")
