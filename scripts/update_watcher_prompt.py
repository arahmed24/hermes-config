#!/usr/bin/env python3
"""Update the hermes-update-watcher cron prompt to the new awaiting-approval
contract, then re-baseline the monitor output."""
import json
import shutil
import time

JOBS = "/Users/openclaw/.hermes/cron/jobs.json"
JOB_ID = "9213b3531e24"

PROMPT = """You are watching upstream Hermes Agent RELEASE TAGS (not commit churn) for Asif. The monitor (hermes_update_watcher.py) outputs one of: (a) "on-latest-tag: ..." = installed version equals newest release tag; (b) "NEW-TAG: ..." = a newer release tag has landed and was never pinged — includes tag name, commit, date, capped commit subjects since the previous tag; (c) "awaiting-approval: ... re-ping-day=N reminded-day=M" = the newest tag was already pinged and the update is awaiting Asif's go-ahead (N = days since original ping, M = days since last reminder); (d) "no-tags: ..."; (e) "offline: ... (streak=N)". DECISION RULES — (b) NEW-TAG: send Asif ONE concise Telegram message: a new Hermes release is out (version + date), one line on the highlights from the subject list (new features, security fixes, notable changes), and the standing plan: I will run "hermes update" to that tag, run "hermes doctor", restart the gateways, verify Telegram/WhatsApp come back, and report. End by asking for the go-ahead. IMMEDIATELY after sending it, run: python3 ~/.hermes/scripts/hermes_update_watcher.py mark-alerted <tag> (records the ping so the watcher stops firing). (c) awaiting-approval: send ONE short reminder ONLY if N is 2, 5 or 8 AND N-M >= 3 — one line: the pending update (name the tag, remind of the standing plan, ask for the go-ahead again); right after sending run: python3 ~/.hermes/scripts/hermes_update_watcher.py mark-reminded. Any other awaiting-approval output: [SILENT]. (a) on-latest-tag and (d) no-tags: [SILENT]. (e) offline: if streak >= 3 send one short note that upstream could not be reached; otherwise [SILENT]. NEVER run hermes update or restart anything — only Asif's explicit go-ahead triggers the update (procedure in the hermes-host-ops skill)."""

backup = JOBS + f".bak-{int(time.time())}"
shutil.copy2(JOBS, backup)
d = json.load(open(JOBS))
for j in d["jobs"]:
    if j["id"] == JOB_ID:
        j["prompt"] = PROMPT
json.dump(d, open(JOBS, "w"), indent=2)
print("prompt updated; backup:", backup)
print("new prompt len:", len(PROMPT))
