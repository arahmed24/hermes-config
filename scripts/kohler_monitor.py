#!/usr/bin/env python3
"""kohler_monitor — transition-aware snapshot of the Kohler DTV+ (K-99695-NA).

Cron --monitor-script (2-minute interval). The DTV+ speaks HTTP/0.9 (raw JSON
body, no status line), so we talk to it with a raw socket.

Output design: the printed line includes a TRANSITION marker that only changes
when the device's state actually changes (ok<->unreachable<->fault, IP change,
clock step-back = self-reboot, recovery). Constant output = suppressed agent
run (no LLM cost); a change = the agent wakes, reads the diff, and messages
Asif. This mirrors the old launchd kohler_watch.py alerting behaviour
(drop / fault / self-reboot / >5-min recovery) without a resident process.

State: ~/.hermes/scripts/data/kohler-monitor-state.json
"""
import json
import os
import re
import socket
import time

# Try the stable DNS name first: the DTV+ is DHCP; the mDNS name
# kohlerdtv.tranquillo.casa always resolves to the current IP, and
# 10.0.10.166 is the raw-IP fallback (kept in case mDNS hiccups).
# 10.0.70.166 was a stale no-route address -> guaranteed Errno 51 OSError that
# made transient one-poll misses look like alarming "unreachable" STATE-CHANGE
# blips; removed 2026-10-23 to match kohler_watch.py (removed there 2026-10-20).
HOSTS = ("kohlerdtv.tranquillo.casa", "10.0.10.166")
STATE = os.path.expanduser("~/.hermes/scripts/data/kohler-monitor-state.json")
COOLDOWN_S = 3600  # match old watcher: suppress repeat alerts for 1h


def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(s):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(s, f)
    os.replace(tmp, STATE)


def fetch():
    last_err = "no-host"
    for host in HOSTS:
        try:
            s = socket.create_connection((host, 80), timeout=8)
            try:
                s.sendall(b"GET /values.cgi HTTP/1.0\r\nHost: " + host.encode() + b"\r\n\r\n")
                chunks = []
                while True:
                    c = s.recv(65536)
                    if not c:
                        break
                    chunks.append(c)
            finally:
                s.close()
            body = b"".join(chunks).decode("utf-8", "replace").strip()
            d = None
            if body.startswith("{"):
                d = json.loads(body)
            else:
                sep = body.find("\r\n\r\n")
                if sep == -1:
                    sep = body.find("\n\n")
                if sep != -1:
                    body2 = body[sep:].lstrip("\r\n")
                    if body2.startswith("{"):
                        d = json.loads(body2)
            if d is None:
                last_err = f"{host}:not-json"
                continue
            return d, host
        except Exception as e:
            last_err = f"{host}:{type(e).__name__}"
    return None, last_err


def clock_minute(d):
    # DTV+ time looks like "9/16/2026 08:15 P -0400". The AM/PM suffix MUST
    # be parsed: dropping it made the stored clock jump 12 h at every
    # noon/midnight crossing, and jump-detection reported those as
    # "self-reboot" (false positives polluting the warranty evidence).
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4}) (\d{1,2}):(\d{2})\s*([AP])\s*M?",
                 str(d.get("time", "")), re.IGNORECASE)
    if not m:
        return 0
    mo, da, yr, hh, mm = map(int, m.groups()[:5])
    if m.group(6).upper() == "P" and hh < 12:
        hh += 12
    elif m.group(6).upper() == "A" and hh == 12:
        hh = 0
    try:
        import datetime
        return int(datetime.datetime(yr, mo, da, hh, mm).timestamp() // 60)
    except Exception:
        return 0


def main():
    prev = load_state()
    prev_status = prev.get("status")
    prev_clock = prev.get("clock")
    prev_ip = prev.get("ip")
    cooldown_until = prev.get("cooldown_until", 0)
    now = time.time()

    d, where = fetch()
    if d is None:
        status, ip, clock = "unreachable", "none", 0
        desc = where
    else:
        vf = d.get("valve1_ErrorFatal")
        vr = d.get("valve1_ErrorResettable")
        v2f = d.get("valve2_ErrorFatal")
        v2r = d.get("valve2_ErrorResettable")
        bad = any(x not in (0, None, False) for x in (vf, vr, v2f, v2r))
        status = "fault" if bad else "ok"
        ip = str(d.get("IP", "?"))
        clock = clock_minute(d)
        desc = f"flags v1={vf}/{vr} v2={v2f}/{v2r} device-time={d.get('time')}"

    # transition detection (mirrors old watcher semantics).
    # NOTE: the device clock ticks every minute, so it must NOT appear in the
    # steady-state output line (the monitor gate hashes exact bytes; a changing
    # clock would fire the LLM every tick). It's stored in state for the
    # reboot jump-detection and only printed on transition lines.
    reboot = False
    if status == "ok" and prev_status == "ok" and prev_clock and clock:
        prev_updated = prev.get("updated")
        if prev_updated:
            # The device clock ticks every minute. Instead of comparing two
            # consecutive samples (which fires on any delayed poll),
            # extrapolate: the clock should read prev_clock + elapsed real
            # time. Robust to poll gaps; still catches a true reset or a
            # forward jump (>5 min deviation).
            expected = prev_clock + (now - prev_updated) / 60
            reboot = abs(clock - expected) > 5
        else:
            reboot = abs(clock - prev_clock) > 3
    if status == "ok" and prev_status == "ok" and prev_ip and ip and prev_ip != ip:
        reboot = True

    new = {
        "status": status,
        "clock": clock,
        "ip": ip,
        "desc": desc,
        "updated": now,
    }

    if status == prev_status and not reboot:
        # constant bytes -> hash gate suppresses the agent run
        save_state(new)
        print(f"KOHLER|{status}|stable|{ip}|no-transition")
        return

    # a transition happened — respect the 1h alert cooldown only if the
    # transition is the SAME status as the last alert.
    last_alert_status = prev.get("last_alert_status")
    if last_alert_status == status and now < cooldown_until and status != "ok":
        save_state(new)
        print(f"KOHLER|{status}|{clock}|{ip}|no-transition(cooldown)")
        return

    down_since = prev.get("down_since")
    if status != "ok":
        new["down_since"] = prev.get("down_since") or time.strftime("%Y-%m-%d %H:%M:%S")
    else:
        new["down_since"] = None

    # recovery note: how long was it down?
    rec = ""
    if status == "ok" and prev_status != "ok" and prev.get("down_since"):
        try:
            ds = time.mktime(time.strptime(prev["down_since"], "%Y-%m-%d %H:%M:%S"))
            rec = f" after ~{(now - ds) / 60:.0f} min down"
        except Exception:
            pass

    reason = "self-reboot" if reboot else (f"recovery{rec}" if status == "ok" else status)
    new["last_alert_status"] = status
    new["cooldown_until"] = now + COOLDOWN_S
    save_state(new)

    if reboot:
        line = f"KOHLER|ok|{clock}|{ip}|SELF-REBOOT (device clock/ip jumped; was {prev_status})"
    elif status == "ok":
        line = f"KOHLER|ok|{clock}|{ip}|RECOVERED{rec} (was {prev_status})"
    else:
        line = f"KOHLER|{status}|{clock}|{ip}|STATE-CHANGE was={prev_status} now={reason} — {desc}"
    print(line)


if __name__ == "__main__":
    main()
