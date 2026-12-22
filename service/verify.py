"""Exercise the service with a throwaway PostgreSQL cluster. Never consult a configured database."""

from concurrent.futures import ThreadPoolExecutor
import logging
from threading import Barrier
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import tempfile
import sys
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
from api import create, initialize, connection  # noqa: E402


def exercise():
    people = [("owner", "engineer", "A"), ("peer", "lead", "A"), ("read", "viewer", "A"), ("other", "lead", "B")]
    users = [dict(name=name, role=role, team=team, token=secrets.token_hex(32)) for name, role, team in people]
    os.environ["NOXPRINT_USERS"] = json.dumps(users)
    headers = [{"Authorization": "Bearer " + u["token"]} for u in users]
    snapshot = dict(
        case_id="a" * 64,
        trip="Practice run",
        version="3.0",
        demo=True,
        finding="Pattern",
        flags="1 / 10",
        peak="0.951",
        forecast="Unavailable",
        analysed="2026-01-01T00:00:00Z",
    )
    path = "/cases/" + snapshot["case_id"]

    def review(client, who, revision, state, status):
        reply = client.post(
            path + "/reviews",
            headers=headers[who],
            json=dict(revision=revision, state=state, owner="A", note="Fixture"),
        )
        assert reply.status_code == status, reply.text

    valid = os.environ["NOXPRINT_USERS"]
    os.environ["NOXPRINT_USERS"] = json.dumps(users + [dict(users[0], name="OWNER", token=secrets.token_hex(32))])
    try:
        create()
    except ValueError as exc:
        assert "distinct within" in str(exc)
    else:
        raise AssertionError("Ambiguous reviewer accepted")
    os.environ["NOXPRINT_USERS"] = valid
    with TestClient(create()) as client:
        assert client.get("/live").status_code == 200
        assert client.get("/ready").status_code == 503
    initialize()
    events = []

    class Capture(logging.Handler):
        def emit(self, record):
            events.append(record.getMessage())

    logger = logging.getLogger("noxprint.audit")
    logger.setLevel(logging.INFO)
    logger.addHandler(Capture())
    with TestClient(create()) as client:
        ready = client.get("/ready")
        assert ready.status_code == 200 and ready.headers["cache-control"] == "no-store"
        assert json.loads(events[-1])["request_id"] == ready.headers["x-request-id"]
        assert client.get("/cases").status_code == 401
        assert client.post("/cases", headers=headers[2], json=snapshot).status_code == 403
        assert client.post("/cases", headers=headers[0], json=snapshot).status_code == 201
        assert client.post("/cases", headers=headers[0], json=snapshot).status_code == 409
        assert client.get(path, headers=headers[3]).status_code == 404
        assert client.get("/cases", headers=headers[3]).json() == []
        review(client, 0, 0, "Investigating", 201)
        review(client, 1, 0, "Action approved", 409)
        review(client, 0, 1, "Action approved", 403)
        review(client, 1, 1, "Action approved", 201)
        review(client, 1, 2, "Resolved", 409)
        review(client, 0, 2, "Verification pending", 201)
        review(client, 1, 3, "Resolved", 201)
        review(client, 0, 4, "Reopened", 201)
        r = client.get(path, headers=headers[2]).json()
        assert r["revision"] == 5 and len(r["history"]) == 5 and r["history"][3]["reviewer"] == "peer"
        barrier = Barrier(2)

        def compete(role):
            barrier.wait(timeout=10)
            return client.post(
                path + "/reviews",
                headers=headers[role],
                json=dict(revision=5, state="Investigating", owner="A", note="Private fixture"),
            ).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(compete, [0, 1])) == [201, 409]
        assert client.get(path, headers=headers[2]).json()["revision"] == 6
        review(client, 1, 6, "Verification pending", 201)
        review(client, 1, 7, "Resolved", 409)
        # Tie creation timestamps deliberately to check stable pagination.
        from psycopg2.extras import Json

        with connection() as c:
            c.executemany(
                "INSERT INTO nox_cases(team,id,data,author) VALUES (%s,%s,%s,%s)",
                [("A", f"{i:064x}", Json(dict(snapshot, case_id=f"{i:064x}")), "owner") for i in range(105)],
            )
        ids = []
        params = {"limit": 29}
        for _ in range(4):
            rows = client.get("/cases", headers=headers[2], params=params).json()
            ids.extend(row["snapshot"]["case_id"] for row in rows)
            params["before"] = ids[-1]
        assert len(set(ids)) == len(ids) == 106 and ids[-1] == snapshot["case_id"]
        assert client.get("/cases", headers=headers[3], params=params).status_code == 404
        assert client.get("/cases", headers=headers[2], params={"limit": 101}).status_code == 422
        assert all(secret not in str(events) for secret in [path, "Private fixture", *[u["token"] for u in users]])
        assert any(json.loads(e)["reviewer"] == "peer" and json.loads(e)["status"] == 409 for e in events)
    print("PASS: readiness, identity, tenant, roles, concurrent reviews, independent closure, paging, audit")
    return path, headers[2]


def contents():
    with connection() as c:
        c.execute("SELECT * FROM nox_cases ORDER BY team,id")
        cases = c.fetchall()
        c.execute("SELECT * FROM nox_decisions ORDER BY team,id,revision")
        return cases, c.fetchall()


def main():
    pg = Path(os.environ.get("NOXPRINT_PGBIN", r"C:\Program Files\PostgreSQL\17\bin"))
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        passwd = secrets.token_hex(20)
        key = root / "initpw"
        key.write_text(passwd + "\n", encoding="ascii")
        cluster = str(root / "pg")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        def run(name, *args):
            subprocess.run([str(pg / name), *args], check=True, timeout=120, stdout=subprocess.DEVNULL)

        run(
            "initdb",
            "-D",
            cluster,
            "-E",
            "UTF8",
            "--locale=C",
            "--auth=scram-sha-256",
            "-U",
            "studio",
            "--pwfile=" + str(key),
        )
        key.unlink()
        run(
            "pg_ctl",
            "-D",
            cluster,
            "-l",
            str(root / "test.log"),
            "-o",
            f"-h 127.0.0.1 -p {port} -c shared_buffers=12MB -c max_connections=12",
            "-w",
            "start",
        )
        try:
            os.environ["NOXPRINT_DSN"] = f"dbname=postgres host=127.0.0.1 port={port} user=studio password={passwd}"
            path, reader = exercise()
            original = contents()
            backup = str(root / "workspace.dump")
            # Only the isolated cluster created above. Never restore into an existing database.
            env = dict(os.environ, PGPASSWORD=passwd, PGHOST="127.0.0.1", PGPORT=str(port), PGUSER="studio")

            def pgcmd(name, *args):
                subprocess.run([str(pg / name), *args], env=env, timeout=90, check=True, stdout=subprocess.DEVNULL)

            pgcmd("pg_dump", "-w", "-Fc", "--no-owner", "--no-acl", "-f", backup, "postgres")
            pgcmd("createdb", "-w", "-T", "template0", "restored")
            pgcmd(
                "pg_restore",
                "-w",
                "--exit-on-error",
                "--single-transaction",
                "--no-owner",
                "--no-acl",
                "-d",
                "restored",
                backup,
            )
            os.environ["NOXPRINT_DSN"] = os.environ["NOXPRINT_DSN"].replace("dbname=postgres ", "dbname=restored ")
            assert contents() == original
            with TestClient(create()) as client:
                assert client.get("/ready").status_code == 200
                recovered = client.get(path, headers=reader).json()
                assert recovered["revision"] == len(recovered["history"]) == 7
            print("PASS: isolated PostgreSQL dump and restore, 106 cases and 7 decision rows matched")
        finally:
            run("pg_ctl", "-D", cluster, "-m", "fast", "-w", "stop")


if __name__ == "__main__":
    main()
