#!/usr/bin/env python3
"""One-time seed of the update-watcher dedup state.

The v2026.9.21 release was ALREADY pinged to Asif on 2026-09-21 19:03 EDT
(the original NEW-TAG alert, reconstructed from state.db). Mark it alerted
with that real timestamp so the new awaiting-approval dedup takes over
without re-pinging.
"""
import json
import datetime
import os

ping_time = datetime.datetime(
    2026, 9, 21, 19, 3, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=-4))
).timestamp()
d = os.path.expanduser("~/.hermes/cron")
os.makedirs(d, exist_ok=True)
with open(os.path.join(d, "hermes-alerted-tags.json"), "w") as f:
    f.write(json.dumps(["v2026.9.21"]))
with open(os.path.join(d, "hermes-alerted-at.json"), "w") as f:
    f.write(json.dumps(ping_time))
import time
print("seeded; pinged", datetime.datetime.fromtimestamp(ping_time),
      "| days since:", int((time.time() - ping_time) // 86400))
