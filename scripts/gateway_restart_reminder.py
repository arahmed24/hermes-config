#!/usr/bin/env python3
"""One-shot reminder: did Asif restart the Hermes gateway to activate compression.enabled=true?
Prints a nudge if not restarted; prints a confirmation and removes this cron job if yes.
Read-only with respect to the gateway (only queries its start time). Safe to run standalone.
"""
import datetime, hashlib, json, os, pwd, re, sys

GATEWAY_LABEL = "ai.hermes.gateway"
BASE = os.path.expanduser("~/.hermes")

def gateway_start() -> str:
    try:
        uid = pwd.getpwnam(os.environ.get("USER", "openclaw")).pw_uid
        out = os.popen(f"launchctl print gui/{uid}/{GATEWAY_LABEL} 2>/dev/null").read()
        m = re.search(r"state = running.*?pid = (\d+)", out, re.S)
        if not m:
            return ""
        pid = int(m.group(1))
        # The launchd holder's own start time is the gateway-restart signal
        # (the holder is respawned whenever the supervised process restarts).
        t = os.popen(f"ps -o lstart= -p {pid} 2>/dev/null").read().strip()
        if t:
            return t
        # Fallback: children of the holder
        for c in os.popen(f"pgrep -P {pid} 2>/dev/null").read().split():
            t = os.popen(f"ps -o lstart= -p {c} 2>/dev/null").read().strip()
            if t:
                return t
        return ""
    except Exception:
        return ""

def job_id() -> str:
    env = os.environ.get("HERMES_CRON_JOB_ID") or ""
    if env:
        return env
    # fall back to matching by name
    try:
        data = json.load(open(os.path.join(BASE, "cron", "jobs.json")))
        for j in data.get("jobs", []):
            if j.get("name") == "gateway-restart-reminder":
                return j.get("id", "")
    except Exception:
        pass
    return ""

def remove_job() -> None:
    jid = job_id()
    if not jid:
        return
    try:
        path = os.path.join(BASE, "cron", "jobs.json")
        data = json.load(open(path))
        jobs = data.get("jobs", [])
        data["jobs"] = [j for j in jobs if j.get("id") != jid]
        data["updated_at"] = datetime.datetime.now().isoformat()
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
    except Exception:
        pass  # never block delivery on cleanup

def is_new_gateway(start: str, fix_time: str) -> bool:
    """True if the gateway process started after `fix_time` (ps lstart format)."""
    fmt = "%a %b %d %H:%M:%S %Y"
    try:
        s = datetime.datetime.strptime(start, fmt)
        f = datetime.datetime.strptime(fix_time, fmt)
        return s > f
    except ValueError:
        return False

FIX_TIME = "Fri Sep 25 20:30:00 2026"  # compression.enabled written at ~20:30 Sep 25; any gateway start before that is pre-fix
start = gateway_start()
now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
is_new = is_new_gateway(start, FIX_TIME)

if not start:
    print(f"⏰ REMINDER ({now}): I can't read the gateway's start time right now. "
          "If you haven't restarted the Hermes gateway yet, do it when convenient from a separate "
          "terminal — it activates the context-compression fix (50% proactive trimming). "
          "The old OpenClaw cleanup is unaffected either way.")
elif not is_new:
    print(f"⏰ REMINDER ({now}): the gateway is still the old process (started {start}). "
          "When you get a minute, restart the Hermes gateway from a separate terminal — "
          "that activates the context-compression fix (proactive trimming at 50% instead of "
          "ballooning to 88%+). This chat stays fine meanwhile.")
else:
    remove_job()
    print(f"✅ Gateway restarted ({start}) — context compression is now active (enabled at 50% threshold, "
          "auto-model). Long conversations will trim proactively going forward. Nothing else to do.")
