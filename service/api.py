"""Optional, explicit team workspace. Run behind an authenticated TLS boundary only."""

import json
import logging
import os
from time import monotonic
from uuid import uuid4
import secrets
from contextlib import contextmanager, closing
from typing import Literal

import psycopg2
from psycopg2.extras import Json
from fastapi import FastAPI, HTTPException, Depends, Request, Query
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

audit = logging.getLogger("noxprint.audit")
auth = HTTPBearer(auto_error=False)


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Snapshot(Payload):
    case_id: str = Field(pattern="^[0-9a-f]{64}$")
    trip: str = Field(min_length=1, max_length=256)
    demo: bool
    version: Literal["3.0"]
    finding: Literal["Pattern", "High NOx", "Data issue", "No alert"]
    flags: str = Field(max_length=50)
    peak: str = Field(max_length=25)
    forecast: str = Field(max_length=80)
    analysed: str = Field(max_length=32)


class Decision(Payload):
    revision: int = Field(ge=0)
    state: Literal["Investigating", "Awaiting peer", "Action approved", "Verification pending", "Resolved", "Reopened"]
    owner: str = Field(min_length=1, max_length=100)
    note: str = Field(min_length=1, max_length=4000)
    priority: Literal["Routine", "High", "Urgent"] = "Routine"


@contextmanager
def connection():
    with closing(psycopg2.connect(os.environ["NOXPRINT_DSN"], connect_timeout=5)) as db, db, db.cursor() as c:
        c.execute("SET LOCAL statement_timeout = 10000")
        c.execute("SET LOCAL lock_timeout = 3000")
        yield c


def initialize():
    with connection() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS nox_cases (
            team text, id text, data jsonb NOT NULL, author text NOT NULL, revision int NOT NULL DEFAULT 0,
            created timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(team,id));
        CREATE INDEX IF NOT EXISTS nox_recent ON nox_cases(team,created DESC,id DESC);
        CREATE TABLE IF NOT EXISTS nox_decisions (
            team text, id text, revision int, data jsonb NOT NULL, author text NOT NULL,
            created timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(team,id,revision),
            FOREIGN KEY(team,id) REFERENCES nox_cases(team,id));""")


def create():
    users = json.loads(os.environ["NOXPRINT_USERS"])
    if not users or len(set(x["token"] for x in users)) != len(users):
        raise ValueError("Configure distinct account tokens.")
    identities = set()
    for u in users:
        if (
            not all(
                isinstance(u.get(k), str) and u[k].strip() == u[k] and u[k].isprintable()
                for k in ("team", "name", "token")
            )
            or not u["name"]
            or not u["team"]
            or u["role"] not in ("viewer", "engineer", "lead")
            or len(u["token"]) < 32
            or not u["token"].isascii()
            or " " in u["token"]
        ):
            raise ValueError("Invalid service identity configuration.")
        identity = (u["team"], u["name"].casefold())
        if identity in identities:
            raise ValueError("Reviewer names must be distinct within each team.")
        identities.add(identity)
    app = FastAPI(title="NOxPrint case review", version="3.0", redoc_url=None)

    @app.middleware("http")
    async def record(request: Request, call_next):
        event = uuid4().hex
        start = monotonic()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = event
            response.headers["Cache-Control"] = "no-store"
            return response
        finally:
            # Do not log raw paths, payloads, credentials or annotation text.
            audit.info(
                json.dumps(
                    dict(
                        request_id=event,
                        route=getattr(request.scope.get("route"), "path", "unknown"),
                        method=request.method,
                        status=status,
                        duration_ms=round(1000 * (monotonic() - start)),
                        reviewer=getattr(request.state, "reviewer", None),
                        team=getattr(request.state, "team", None),
                    )
                )
            )

    @app.exception_handler(psycopg2.Error)
    async def unavailable(request, exc):
        return JSONResponse({"detail": "Review storage unavailable"}, status_code=503)

    @app.get("/live")
    def live():
        return {"status": "up"}

    @app.get("/ready")
    def ready():
        with connection() as c:
            c.execute("""SELECT c.team,c.id,c.revision,c.data,c.created,c.author,
                         d.data,d.revision,d.created,d.author
                         FROM nox_cases c JOIN nox_decisions d USING (team,id) LIMIT 0""")
        return {"status": "ready"}

    def account(request: Request, credentials=Depends(auth)):
        supplied = credentials.credentials if credentials else ""
        for u in users:
            if supplied.isascii() and secrets.compare_digest(u["token"], supplied):
                request.state.reviewer = u["name"]
                request.state.team = u["team"]
                return u
        raise HTTPException(401, "Authentication required")

    def permit(user, lead=False):
        if user["role"] == "viewer" or (lead and user["role"] != "lead"):
            raise HTTPException(403, "Insufficient role")

    @app.post("/cases", status_code=201)
    def publish(body: Snapshot, user=Depends(account)):
        permit(user)
        with connection() as c:
            c.execute(
                "INSERT INTO nox_cases(team,id,data,author) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (user["team"], body.case_id, Json(body.model_dump()), user["name"]),
            )
            if not c.rowcount:
                raise HTTPException(409, "Case exists")
        return {"case_id": body.case_id, "revision": 0}

    @app.get("/cases")
    def recent(
        user=Depends(account),
        limit: int = Query(100, ge=1, le=100),
        before: str | None = Query(None, pattern="^[0-9a-f]{64}$"),
    ):
        with connection() as c:
            team = user["team"]
            args = [team]
            predicate = ""
            if before is not None:
                c.execute("SELECT created,id FROM nox_cases WHERE team=%s AND id=%s", (team, before))
                cursor = c.fetchone()
                if not cursor:
                    raise HTTPException(404, "Unknown cursor")
                predicate = " AND (created,id) < (%s,%s)"
                args.extend(cursor)
            c.execute(
                "SELECT data,revision,author,created FROM nox_cases WHERE team=%s"
                + predicate
                + " ORDER BY created DESC,id DESC LIMIT %s",
                (*args, limit),
            )
            return [dict(snapshot=d, revision=r, published_by=a, time=t) for d, r, a, t in c.fetchall()]

    @app.get("/cases/{key}")
    def read(key: str, user=Depends(account)):
        with connection() as c:
            c.execute("SELECT data,revision FROM nox_cases WHERE team=%s AND id=%s FOR SHARE", (user["team"], key))
            record = c.fetchone()
            if not record:
                raise HTTPException(404, "Unknown case")
            c.execute(
                "SELECT revision,data,author,created FROM nox_decisions WHERE team=%s AND id=%s ORDER BY revision",
                (user["team"], key),
            )
            return dict(
                snapshot=record[0],
                revision=record[1],
                history=[dict(revision=r, decision=d, reviewer=a, time=t) for r, d, a, t in c.fetchall()],
            )

    @app.post("/cases/{key}/reviews", status_code=201)
    def review(key: str, body: Decision, user=Depends(account)):
        permit(user, body.state in {"Action approved", "Resolved"})
        with connection() as c:
            pair = (user["team"], key)
            c.execute("SELECT revision FROM nox_cases WHERE team=%s AND id=%s FOR UPDATE", pair)
            revision = c.fetchone()
            if not revision:
                raise HTTPException(404, "Unknown case")
            if revision[0] != body.revision:
                raise HTTPException(409, "Refresh before recording a decision")
            c.execute(
                "SELECT data->>'state',author FROM nox_decisions WHERE team=%s AND id=%s ORDER BY revision DESC LIMIT 1",
                pair,
            )
            state, actor = c.fetchone() or ("Open", None)
            if (
                (state == "Resolved") != (body.state == "Reopened")
                or body.state == "Resolved"
                and (state != "Verification pending" or actor == user["name"])
            ):
                raise HTTPException(409, "Require a separate verifying lead for closure and reopen closed cases first")
            next_revision = body.revision + 1
            c.execute(
                "INSERT INTO nox_decisions(team,id,revision,data,author) VALUES (%s,%s,%s,%s,%s)",
                (*pair, next_revision, Json(body.model_dump()), user["name"]),
            )
            c.execute("UPDATE nox_cases SET revision=%s WHERE team=%s AND id=%s", (next_revision, *pair))
            return dict(revision=next_revision)

    return app
