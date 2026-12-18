#!/usr/bin/env python3
"""Re-baseline the hermes-update-watcher job: run the (fixed) monitor script,
store its stripped stdout as monitor_last_output.txt, and set the matching
monitor_state hash in jobs.json. Backs up jobs.json first.

Usage: python3 rebaseline_watcher.py [job-id]  (default 9213b3531e24)
"""
import hashlib
import json
import shutil
import subprocess
import sys
import time

JOB_ID = sys.argv[1] if len(sys.argv) > 1 else "9213b3531e24"
JOBS = "/Users/openclaw/.hermes/cron/jobs.json"
SCRIPT = "/Users/openclaw/.hermes/scripts/hermes_update_watcher.py"
LAST_OUTPUT = f"/Users/openclaw/.hermes/cron/output/{JOB_ID}/monitor_last_output.txt"

# Two runs must agree (byte-stability gate).
a = subprocess.run(["python3", SCRIPT], capture_output=True, text=True, timeout=120).stdout
b = subprocess.run(["python3", SCRIPT], capture_output=True, text=True, timeout=120).stdout
assert a == b, "monitor output is NOT stable between runs:\n%r\n%r" % (a, b)
new_bytes = a.strip()
open(LAST_OUTPUT, "w").write(new_bytes)
h = hashlib.sha256(new_bytes.encode()).hexdigest()

backup = JOBS + f".bak-{int(time.time())}"
shutil.copy2(JOBS, backup)

d = json.load(open(JOBS))
for j in d["jobs"]:
    if j["id"] == JOB_ID:
        j["monitor_state"] = {
            "last_output_hash": h,
            "last_changed_at": time.strftime("%Y-%m-%dT%H:%M:%S.%f%z", time.localtime()),
        }
json.dump(d, open(JOBS, "w"), indent=2)
print("rebaselined hash:", h)
print("output first line:", new_bytes.splitlines()[0])
print("backup:", backup)
