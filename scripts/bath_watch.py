#!/usr/bin/env python3
"""
bath_watch.py — Master bathroom humidity/temp + exhaust + Kohler shower logger.

Pure logger: appends one CSV row per tick to ~/.hermes/cache/bath_watch.csv.
NO agent run, no delivery. Stdout empty on success (silent tick).
Prints one short line only when the HA read has failed for a while
(30 min, then hourly), so a dead sensor becomes visible exactly once-ish.

Used to learn when humidity rises/falls around real showers, to later
tune an exhaust-on/off automation (hysteresis thresholds + debounce).
"""
import json
import os
import sys
import urllib.request
from datetime import datetime

HOME = os.path.expanduser("~")
CSV = os.path.join(HOME, ".hermes/cache/bath_watch.csv")
STATE = os.path.join(HOME, ".hermes/cache/bath_watch_state.json")
TOKEN = open(os.path.join(HOME, ".hermes/secrets/homeassistant.txt")).read().strip().splitlines()[-1]
HA = "http://homeassistant:8123/api/states"

ENTS = {
    "hum": "sensor.master_bathroom_temp_and_humidity_humidity",
    "temp": "sensor.master_bathroom_temp_and_humidity_temperature",
    "exhaust": "switch.master_shower_masterbath_exhaust",
    "kohler": "binary_sensor.kohler_shower_status",
}

def load_state():
    try:
        return json.load(open(STATE))
    except Exception:
        return {"fail_streak": 0, "last_fail_notified": 0}

def save_state(d):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(d, open(STATE, "w"))

def fetch_states():
    req = urllib.request.Request(HA, headers={"Authorization": "Bearer " + TOKEN})
    raw = urllib.request.urlopen(req, timeout=20)
    data = json.load(raw)
    got = {}
    for s in data:
        eid = s.get("entity_id")
        for key, target in ENTS.items():
            if eid == target:
                v = s.get("state")
                got[key] = v if v not in (None, "") else "empty"
    return got

def main():
    st = load_state()
    try:
        got = fetch_states()
        missing = [k for k in ENTS if k not in got]
        if len(missing) == len(ENTS):
            raise RuntimeError("no target entities in states")
    except Exception as e:
        st["fail_streak"] = st.get("fail_streak", 0) + 1
        st["last_error"] = str(e)[:120]
        n = st["fail_streak"]
        # notify at 30 min (6 ticks) and then hourly (every 12 ticks)
        if n == 6 or (n > 6 and (n - 6) % 12 == 0):
            print("bath logger: HA read failing for %d min (last: %s)" % (n * 5, st["last_error"]))
        save_state(st)
        return

    # success — reset streak
    if st.get("fail_streak", 0) >= 6:
        # was down long enough that Asif got pinged; say it's back
        print("bath logger: back up (was down %d min)" % (st["fail_streak"] * 5))
    st["fail_streak"] = 0
    save_state(st)

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    row = [now] + [str(got.get(k, "n/a")) for k in ("hum", "temp", "exhaust", "kohler")]
    os.makedirs(os.path.dirname(CSV), exist_ok=True)
    new = not os.path.exists(CSV)
    with open(CSV, "a") as f:
        if new:
            f.write("ts,humidity_pct,temp_f,exhaust,kohler_shower\n")
        f.write(",".join(row) + "\n")

if __name__ == "__main__":
    main()
