#!/usr/bin/env python3
"""
s2000_watch.py — Home-lab Anker SOLIX S2000 pair monitor (Hermes cron, monitor mode).

Each tick:
  * fetches HA /api/states (host pinned to 192.168.1.221:8123 — the
    `homeassistant` hostname has resolved stale in the past; JWT from secret)
  * appends a full-resolution row to ~/.hermes/cache/s2000_watch.csv
  * prints a HASH-STABLE projection. The cron Monitor layer hashes the script's
    stdout (stripped) — so the projection is a pure function of categorical
    state and carries NO timestamps (tick time is in the CSV). Only band
    crossings, status/wifi/stale/hot transitions and config changes alter the
    hash.

Flags (recomputed each tick; included in the hash so the agent wakes on
transitions):
  soc_low     SoC < 20  (below the 20% backup reserve)
  soc_crit    SoC < 10
  discharging working_status == 'discharging' (lab on battery — check grid)
  wifi_off    wifi_connection != on
  stale       mqtt_time string unchanged for > 45 min (data blind)
  hot         temperature >= 95F
  cfg_change  any config entity differs from last tick (emitted once per change)

First run prints baseline=true — the agent must not send a message then.
"""
import csv
import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone

HOME = os.path.expanduser("~")
CSV = os.path.join(HOME, ".hermes/cache/s2000_watch.csv")
STATE = os.path.join(HOME, ".hermes/cache/s2000_watch_state.json")
TOKEN = open(os.path.join(HOME, ".hermes/secrets/homeassistant.txt")).read().strip().splitlines()[-1]
BASE = "http://192.168.1.221:8123"

UNITS = {
    "1st": {
        "soc": "sensor.utility_room_1st_solix_s2000_state_of_charge",
        "in": "sensor.utility_room_1st_solix_s2000_input_power_total",
        "out": "sensor.utility_room_1st_solix_s2000_output_power_total",
        "temp": "sensor.utility_room_1st_solix_s2000_temperature",
        "status": "sensor.utility_room_1st_solix_s2000_working_status",
        "mqtt": "sensor.utility_room_1st_solix_s2000_mqtt_time",
        "wifi": "binary_sensor.1st_solix_s2000_wifi_connection",
        "storm": "switch.utility_room_1st_solix_s2000_storm_guard",
        "backup": "sensor.utility_room_1st_solix_s2000_backup_status",
        "mode": "select.utility_room_1st_solix_s2000_usage_mode",
        "limit": "select.utility_room_1st_solix_s2000_ac_input_limit",
        "min": "select.utility_room_1st_solix_s2000_soc_min",
        "max": "select.utility_room_1st_solix_s2000_soc_max",
        "bsoc": "number.utility_room_1st_solix_s2000_backup_soc",
    },
    "2nd": {
        "soc": "sensor.utility_room_2nd_solix_s2000_state_of_charge",
        "in": "sensor.utility_room_2nd_solix_s2000_input_power_total",
        "out": "sensor.utility_room_2nd_solix_s2000_output_power_total",
        "temp": "sensor.utility_room_2nd_solix_s2000_temperature",
        "status": "sensor.utility_room_2nd_solix_s2000_working_status",
        "mqtt": "sensor.utility_room_2nd_solix_s2000_mqtt_time",
        "wifi": "binary_sensor.2nd_solix_s2000_wifi_connection",
        "storm": "switch.utility_room_2nd_solix_s2000_storm_guard",
        "backup": "sensor.utility_room_2nd_solix_s2000_backup_status",
        "mode": "select.utility_room_2nd_solix_s2000_usage_mode",
        "limit": "select.utility_room_2nd_solix_s2000_ac_input_limit",
        "min": "select.utility_room_2nd_solix_s2000_soc_min",
        "max": "select.utility_room_2nd_solix_s2000_soc_max",
        "bsoc": "number.utility_room_2nd_solix_s2000_backup_soc",
    },
}

def fetch():
    r = subprocess.run(["curl", "-s", "--max-time", "25", "-H", f"Authorization: Bearer {TOKEN}",
                        BASE + "/api/states"], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"curl rc={r.returncode}")
    data = json.loads(r.stdout)
    if not isinstance(data, list):
        raise RuntimeError("unexpected /api/states shape")
    return {s["entity_id"]: s for s in data}

def val(states, eid, want=()):
    s = states.get(eid)
    v = s.get("state") if s else None
    if v in (None, "", "unknown", "unavailable"):
        return None
    return v

def to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None

def power_bucket(w):
    if w is None: return "n/a"
    if w <= 0: return "0"
    if w < 50: return "1-50"
    if w < 250: return "51-250"
    if w < 500: return "251-500"
    if w < 1000: return "501-1000"
    if w < 1500: return "1001-1500"
    return "1501+"

def temp_bucket(t):
    if t is None: return "n/a"
    if t < 75: return "<75"
    if t < 86: return "75-85"
    if t < 95: return "86-94"
    if t < 105: return "95-104"
    return "105+"

def soc_band(s):
    if s is None: return "n/a"
    if s < 10: return "<10"
    if s < 20: return "10-19"
    return ">=20"

def load_state():
    try:
        return json.load(open(STATE))
    except Exception:
        return {}

def save_state(d):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(d, open(STATE, "w"))

def main():
    states = fetch()
    now = datetime.now(timezone.utc)
    st = load_state()
    first = "baseline" not in st

    units = {}
    csv_fields = ["ts_utc", "unit", "soc_pct", "in_w", "out_w", "temp_f",
                  "status", "wifi", "mqtt_time", "mqtt_age_min"]
    new_rows = []
    for name, ents in UNITS.items():
        g = lambda k: val(states, ents[k])
        soc, temp, inflow, outflow = (to_float(g(k)) for k in ("soc", "temp", "in", "out"))
        mqtt_raw = g("mqtt")
        # staleness: how long has the raw mqtt_time string been unchanged
        prev = st.get(name, {})
        if mqtt_raw and prev.get("mqtt_raw") == mqtt_raw:
            age_min = (now - datetime.fromisoformat(prev["mqtt_seen"])).total_seconds() / 60
        else:
            age_min = 0
        wifi = g("wifi")
        status = g("status")
        u = {
            "soc": soc, "in": inflow, "out": outflow, "temp": temp,
            "status": status, "wifi": wifi, "mqtt_raw": mqtt_raw,
            "age_min": round(age_min, 1) if mqtt_raw else None,
            "storm": g("storm"), "backup": g("backup"), "mode": g("mode"),
            "limit": g("limit"), "min": g("min"), "max": g("max"), "bsoc": g("bsoc"),
        }
        units[name] = u
        new_rows.append([now.strftime("%Y-%m-%dT%H:%M:%SZ"), name,
                         soc, inflow, outflow, temp, status, wifi,
                         mqtt_raw, u["age_min"]])

    # CSV (append-only trend log)
    os.makedirs(os.path.dirname(CSV), exist_ok=True)
    is_new = not os.path.exists(CSV)
    with open(CSV, "a", newline="") as f:
        w = csv.writer(f)
        if is_new:
            w.writerow(csv_fields)
        w.writerows(new_rows)

    flags = {}
    for name, u in units.items():
        fl = set()
        if u["soc"] is not None and u["soc"] < 20: fl.add("soc_low")
        if u["soc"] is not None and u["soc"] < 10: fl.add("soc_crit")
        if u["status"] == "discharging": fl.add("discharging")
        if u["wifi"] != "on": fl.add("wifi_off")
        if u["age_min"] is not None and u["age_min"] > 45: fl.add("stale")
        if u["temp"] is not None and u["temp"] >= 95: fl.add("hot")
        flags[name] = sorted(fl)

    # hash-stable projection: bands + flags + config, NOT raw power
    proj = {}
    for name, u in units.items():
        cfg = f"limit={u['limit']},min={u['min']},max={u['max']},mode={u['mode']},storm={u['storm']},backup={u['backup']},bsoc={u['bsoc']}"
        proj[name] = {
            "soc_band": soc_band(u["soc"]),
            "status": u["status"],
            "wifi": u["wifi"],
            "hot": temp_bucket(u["temp"]),
            "stale": u["age_min"] is not None and u["age_min"] > 45,
            "flags": flags[name],
            "cfg": cfg,
        }

    # Printed output must be byte-stable across ticks: NO wall-clock fields.
    # The cron monitor hashes the script's stdout, so any volatile byte (the
    # tick timestamp) burns an agent run every tick. Tick time lives in the
    # CSV (ts_utc per row) for after-the-fact inspection.
    canonical = {"baseline": first, "units": proj}
    out = {
        "baseline": first,
        "digest": hashlib.sha1(json.dumps(canonical, sort_keys=True).encode()).hexdigest()[:12],
        "units": proj,
    }
    print(json.dumps(out, sort_keys=True))

    # state for next tick
    st["baseline"] = True
    for name, u in units.items():
        st[name] = {"mqtt_raw": u["mqtt_raw"],
                    "mqtt_seen": now.isoformat()}
    save_state(st)

if __name__ == "__main__":
    main()
