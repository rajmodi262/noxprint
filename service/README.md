# Optional team review service

The Windows program is entirely local. This separate source-only FastAPI application lets an authorized team publish a small review snapshot and exchange revisioned decisions. No data is uploaded automatically and no background service is installed. Use a dedicated, authorized PostgreSQL database. Test only with de-identified examples until IT approves deployment.

## Local test

Create a dedicated Python environment. Install service/requirements.txt. Run `python service/verify.py` from the project root to create a disposable, password-protected PostgreSQL cluster bound to loopback on a random port. The default is PostgreSQL 17 on Windows. Set NOXPRINT_PGBIN to the directory containing initdb and pg_ctl for other installations. The test stops the cluster and removes its temporary files. It never uses your current database configuration.

## Supervised demonstration

Configure NOXPRINT_DSN in the service environment with credentials from a secret store. Set NOXPRINT_USERS to a JSON array of objects with name, team, role and token. Use individual high-entropy random ASCII tokens at least 32 characters long, unique reviewer names and a dedicated team for the demonstration. Keep secrets out of source, exports and shell history. Tokens are a local prototype mechanism. Before any shared rollout add managed identity, transport security, credential rotation, rate controls, retention, centrally managed audit storage and operational monitoring.

Run `python -c "from service.api import initialize; initialize()"` once on the approved empty database. This creates nox_cases and nox_decisions. Use a separate least-privilege runtime account. Run `python -m uvicorn service.api:create --factory --host 127.0.0.1 --port 8040` for a local demonstration. Stop with Ctrl+C.

1. On the desktop open Reports and Save snapshot. Inspect the JSON. It includes the input trip label, case ID and model result, excluding raw samples, review notes and attachments.
2. Open the loopback service's /docs interface. Authorize with the assigned bearer credential. POST the JSON object to /cases. The initial revision is zero. A duplicate returns HTTP 409.
3. A peer can GET /cases or /cases/{key}. Use the complete case ID for key. The list returns at most the 100 most recent cases in the caller's team.
4. POST /cases/{key}/reviews with revision, state, owner, note and priority. A stale revision returns HTTP 409. Retrieve current evidence before trying again. GET the same case to read the shared UTC history.
5. The local analyst records the verified reply against the matching case. Local and service histories remain distinct. This service does not transmit instructions to hardware.

| Role | Capabilities inside one team |
|---|---|
| viewer | Read snapshots and their review history |
| engineer | Publish snapshots and add non-approval decisions |
| lead | Also approve actions and resolve cases after another reviewer requests verification |

The service records the configured reviewer identity. A team lead still owns the real approval process. No account, reviewer or field trial is implied by the demonstration.

## Pilot operations

Start the service from the source root after configuring its environment and initialising the schema. The pilot command below sends review activity to stderr and disables the server's ordinary access log. Enable this only in an approved logging environment.

~~~powershell
python -m uvicorn service.api:create --factory --host 127.0.0.1 --port 8040 --no-access-log --log-config service/logging.json
~~~

- GET /live reports process availability. GET /ready checks access to both tables. Neither returns any case data. Database failures return HTTP 503. Queries have a ten-second statement timeout and a three-second lock timeout.
- Responses include X-Request-ID and Cache-Control set to no-store. The noxprint.audit logger emits a request ID, method, route template, status, latency, authenticated name and team. Treat reviewer identities as restricted information. The application event excludes raw paths, credentials, case bodies and notes. Review server, proxy and exception log settings separately.
- GET /cases?limit=25 lists a team in descending creation order with case ID as a tiebreaker. For the next page add &before= followed by the last snapshot.case_id. The maximum page size is 100. A missing cursor or one outside the team returns 404.
- Re-run initialize with the schema owner when upgrading an existing demonstration to add the paging index. Unique reviewer names within a team are enforced without case distinctions. On a revision conflict refresh the latest evidence before attempting a new decision.
- The verification program races two reviews of the same revision, exercises team boundaries and reads 106 test cases across four pages. It uses pg_dump and pg_restore from the same PostgreSQL bin directory to restore a fresh database in the disposable cluster. It compares every case and decision row and then reopens the case through the API. This checks database recovery in the drill. Site-wide continuity, secrets, grant restoration, backups off the machine and recovery objectives remain the deployment owner's responsibility.
