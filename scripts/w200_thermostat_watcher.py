#!/usr/bin/env python3
"""W200 thermostat watcher — categorical, byte-stable digest from the HA API.

Prints: digest=..., fetch_errors=..., then one JSON line of banded signals.
The cron monitor hashes the stripped stdout; only real band/state flips run the agent.

Signals (per hub): temperature band (2F steps), cooling activity (power band or
hvac_action), preset mode, target band, occupancy. Plus HA reachability.
"""
import hashlib
import json
import os
import subprocess

TOKEN = open(os.path.expanduser("~/.hermes/secrets/homeassistant.txt")).read().strip()
BASE = os.environ.get("HA_BASE", "http://homeassistant:8123")
STATE = os.path.expanduser("~/.hermes/cron/w200-watcher-state.json")

LIVING = {
    "temp": "sensor.thermostat_hub_w200_temperature",
    "climate": "climate.thermostat_hub_w200",
    "power": "sensor.living_room_air_handler_power_minute_average",
    "occ": "binary_sensor.living_room_living_room_thermostat_occupancy",
}
GUEST = {
    "temp": "sensor.thermostat_hub_w200_temperature_2",
    "climate": "climate.thermostat_hub_w200_2",
    "power": None,
    "occ": "binary_sensor.thermostat_hub_w200_occupancy_2",
}


def temp_band(t):
    if t is None:
        return "n/a"
    t = float(t)
    if t < 66:
        return "<66"
    if t >= 92:
        return "92+"
    lo = int(t // 2 * 2)
    return f"{lo}-{lo + 2}"


def power_band(p):
    if p is None:
        return "n/a"
    p = float(p)
    if p < 30:
        return "fan/idle"
    if p < 150:
        return "moderate"
    return "compressor"


def fetch_states():
    r = subprocess.run(
        ["curl", "-s", "--max-time", "25", "-H", f"Authorization: Bearer {TOKEN}",
         BASE + "/api/states"],
        capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"curl rc={r.returncode}")
    d = json.loads(r.stdout)
    if not isinstance(d, list):
        raise RuntimeError("unexpected response shape")
    return {s["entity_id"]: s for s in d}


def get(states, eid, key=None):
    s = states.get(eid)
    if not s or s.get("state") in ("unknown", "unavailable"):
        return None
    if key is None:
        v = s.get("state")
    else:
        v = (s.get("attributes") or {}).get(key)
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return v


def hub_signals(states, spec):
    out = {}
    t = get(states, spec["temp"])
    out["temp"] = temp_band(t) if t is not None else "n/a"
    clim = states.get(spec["climate"])
    attrs = (clim or {}).get("attributes") or {}
    action = attrs.get("hvac_action")
    if spec["power"] is not None:
        out["cooling"] = power_band(get(states, spec["power"]))
    else:
        out["cooling"] = action or "n/a"
    out["preset"] = attrs.get("preset_mode") or "n/a"
    hi = attrs.get("target_temp_high")
    lo = attrs.get("target_temp_low")
    out["targets"] = f"{lo}/{hi}" if lo is not None and hi is not None else "n/a"
    occ = get(states, spec["occ"])
    out["occ"] = str(occ) if occ is not None else "n/a"
    return out


def main():
    try:
        states = fetch_states()
        streak = 0
        errors = 0
        digest_src = {
            "ha": "up",
            "living": hub_signals(states, LIVING),
            "guest": hub_signals(states, GUEST),
        }
    except Exception:
        errors = 1
        try:
            st = json.load(open(STATE))
            streak = st.get("offline_streak", 0) + 1
        except Exception:
            streak = 1
        json.dump({"offline_streak": streak}, open(STATE, "w"))
        blob = json.dumps({"ha": f"offline streak={streak}"}, sort_keys=True)
        print(f"digest={hashlib.sha1(blob.encode()).hexdigest()[:12]}")
        print(f"fetch_errors={errors}")
        print(blob)
        return
    if errors == 0:
        json.dump({"offline_streak": 0}, open(STATE, "w"))
    blob = json.dumps(digest_src, sort_keys=True)
    print(f"digest={hashlib.sha1(blob.encode()).hexdigest()[:12]}")
    print(f"fetch_errors={errors}")
    print(blob)


if __name__ == "__main__":
    main()
