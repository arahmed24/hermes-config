#!/usr/bin/env python3
"""Restore the dedup clocks to the ORIGINAL v2026.9.21 ping time
(2026-09-21 19:03 EDT) after the subcommand test runs reset them to now."""
import json
import datetime
import os

d = os.path.expanduser("~/.hermes/cron")
ping_time = datetime.datetime(
    2026, 9, 21, 19, 3, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=-4))
).timestamp()
open(os.path.join(d, "hermes-alerted-at.json"), "w").write(json.dumps(ping_time))
open(os.path.join(d, "hermes-reminded-at.json"), "w").write(json.dumps(ping_time))
import time
print("restored; days since ping:", int((time.time() - ping_time) // 86400))
