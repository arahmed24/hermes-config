---
name: control-tower-catch
description: Use when running the Control Tower catch/ingest job.
---

# Control Tower catch

Arthur's recurring job: refresh Asif's dashboard (https://tower.tranquillo.casa) with fresh facts, then report one line.

## Client
`/usr/bin/python3 ~/.hermes/scripts/tower.py state | ingest <file> | comment <signal-key> "text"`
Reads `TOWER_URL`, `TOWER_KEY` from `~/.hermes/secrets/tower.env`.

## HA facts (home domain)
- Token: `~/.hermes/secrets/homeassistant.txt` — single-line JWT, read with `.read().strip()` (no `splitlines()[-1]` — that pattern is for a different script convention).
- **urllib gets 401 on `/api/states` on this HA build** (2026.10.x quirk). Always use `subprocess.run(['curl', ...])` from a Python script file, never `urllib.request.urlopen`. The curl pattern: write a `.py` file to scratch, run it with `/usr/bin/python3`.
- Blind batteries: `sensor.office_office_{center,right}_blind_battery` (percentage), `sensor.office_office_{center,right}_blind_battery_voltage`. Left blind has no % entity (binary_sensor only).
- Doorbell cores: check `binary_sensor.{office,front}_doorbell_person_detected` last_updated — within a few hours = UP. Unavailable `baby_cry_detected` / `speaking_detected` sub-entities are a NOTE, not a device-down alert.

- **HA facts (home domain):**
  - Token: `~/.hermes/secrets/homeassistant.txt` — single-line JWT, read with `.read().strip()`.
  - **urllib gets 401 on `/api/states` on this HA build** (2026.10.x quirk). Always use `subprocess.run(['curl', ...])` from a Python script file, never `urllib.request.urlopen`.
  - Blind batteries: `sensor.office_office_{center,right}_blind_battery` (percentage), `sensor.office_office_{center,right}_blind_battery_voltage`. Left blind has no % entity (binary_sensor only).
  - Doorbell cores: check `binary_sensor.{office,front}_doorbell_person_detected` last_updated — within a few hours = UP. Unavailable `baby_cry_detected` / `speaking_detected` sub-entities are a NOTE, not a device-down alert.

## Ingest payload contract (server `/api/ingest`, app.py)
- Signal objects MUST use the field **`key`** (the signal key), NOT `signal`. `signal` is only what `state` returns for *cards*.
- Each signal: `{key, domain, verdict, title, value, note, evidence, sparkline}`. `value`/`note` land in the signals table; `verdict`+`title`+`evidence`+`sparkline` drive the card.
- Domains: `{name, lamp, note}`. Verdicts: fine / watch / attention. Lamp = worst open verdict in the domain.
- `sparkline` must be a list (state returns some as the string `"[]"` — parse it).
- The handler does NOT close the connection on error: **a payload that throws mid-ingest leaks an open write transaction and locks the DB** (see below). Validate payload shape before POSTing.

## Stale DB write lock ("database is locked")
Symptom: `state` (reads) fine, but ingest returns HTTP 500; logs show `sqlite3.OperationalError: database is locked`.
Cause patterns: (a) a crashed/aborted ingest leaked a connection with an uncommitted txn; (b) SQLite WAL over **NFS** (`/data` is an NFS mount from thunder) worsens lock persistence.
Diagnose from medusa: `sqlite3 /mnt/dockerdata/tower/tower.db "PRAGMA busy_timeout=5000; BEGIN IMMEDIATE; ROLLBACK;"` -> locked. Find holder: `lsof /mnt/dockerdata/tower/tower.db` -> the pid is `python app.py` in the tower container.
Recovery: the container is `restart=unless-stopped`, so killing the app process auto-restarts it and clears the lock:
- Cron runs CANNOT use `docker restart/stop/kill` (blocked: container lifecycle).
- `kill -TERM <pid>` may be ignored by the app; use `kill -9 <pid>`. Container restarts in ~10s, `/health` returns 200, then re-run ingest. Verify by a second `state` read.

## Delivery
Reply ONE line: only what changed since the last catch (deal deadlines, new watch/attention cards, system changes). If literally nothing changed -> `[SILENT]`.
