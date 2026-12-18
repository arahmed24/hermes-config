#!/usr/bin/env python3
"""studio_health_watch — Mac Studio M2 Max (10.0.10.193) reachability + inference health.

Cron --monitor-script, every 30m. The Studio went unreachable on 2026-12-10
(VLAN segmentation, not sleep) and nobody noticed until asked. This watcher
probes it and prints a STABLE categorical snapshot:

  ping     ok / fail
  ssh      ok / fail  (port 22)
  bridge   ok / fail  (port 11435, /v1/models answers)
  inference ok / fail (real chat completion returns)
  model    loaded / none  (ollama ps via bridge)

Any transition => digest change => agent runs and pings Asif. Edge-triggered:
alert on the DOWN edge (ok→fail) and the RECOVERY edge (fail→ok); stay silent
while the state is unchanged.

Categorical only — no latencies, no timestamps in the hashed projection.
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path

HOST = "10.0.10.193"
BRIDGE = f"http://{HOST}:11435"
STATE = Path.home() / ".hermes" / "cron" / "studio-health-watch-state.json"
SSH_KEY = str(Path.home() / ".ssh" / "studio_key")
SSH_USER = "arahmed"


def run(cmd, timeout=15):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout
    except Exception:
        return 1, ""


def probe_ping():
    rc, out = run(["ping", "-c", "2", "-W", "3000", HOST], timeout=12)
    loss = re.search(r"([\d.]+)% packet loss", out)
    if rc == 0 and loss and float(loss.group(1)) < 100:
        return "ok"
    return "fail"


def probe_port(port, timeout=6):
    rc, _ = run(["nc", "-z", "-w", str(timeout), HOST, str(port)], timeout=timeout + 4)
    return "ok" if rc == 0 else "fail"


def probe_bridge():
    """GET /v1/models — must return JSON with a data array."""
    rc, out = run(["curl", "-s", "--max-time", "10", f"{BRIDGE}/v1/models"], timeout=15)
    if rc == 0 and '"data"' in out:
        return "ok", out
    return "fail", ""


def probe_inference():
    """Real chat completion — the only probe that proves the model serves."""
    body = json.dumps({
        "model": "qwen4-35b-a3b:latest",
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 4,
    })
    rc, out = run(["curl", "-s", "--max-time", "60", "-X", "POST",
                   f"{BRIDGE}/v1/chat/completions",
                   "-H", "Content-Type: application/json", "-d", body], timeout=70)
    if rc == 0 and '"choices"' in out:
        return "ok"
    return "fail"


def probe_model_loaded():
    """Is a model resident in GPU memory? (ollama ps via SSH)

    ollama lives at /opt/homebrew/bin/ollama and is NOT on the non-interactive
    SSH PATH — call it by absolute path (verified 2026-12-10).
    """
    rc, out = run(["ssh", "-i", SSH_KEY, "-o", "BatchMode=yes",
                   "-o", "ConnectTimeout=8", "-o", "StrictHostKeyChecking=accept-new",
                   f"{SSH_USER}@{HOST}", "/opt/homebrew/bin/ollama ps"], timeout=20)
    if rc == 0 and out.strip():
        # e.g. "NAME ... SIZE ... PROCESSOR ... 100% GPU"
        return "loaded" if "GPU" in out or "CPU" in out else "none"
    return "unknown"


def load_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def save_state(st):
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(st, indent=1))
    except Exception:
        pass


def main():
    st = load_state()
    prev = st.get("last", {})

    ping = probe_ping()
    ssh = probe_port(22)
    bridge_ok, _ = probe_bridge()
    bridge = bridge_ok
    inference = probe_inference() if bridge_ok == "ok" else "fail"
    model = probe_model_loaded() if ssh == "ok" else "unknown"

    sig = {"ping": ping, "ssh": ssh, "bridge": bridge,
           "inference": inference, "model": model}

    # Overall: healthy only when ping+ssh+bridge+inference all ok.
    healthy = all(sig[k] == "ok" for k in ("ping", "ssh", "bridge", "inference"))
    sig["overall"] = "healthy" if healthy else "down"

    st = {"last": sig, "prev_overall": prev.get("overall", "")}
    save_state(st)

    blob = json.dumps(sig, sort_keys=True)
    digest = hashlib.sha1(blob.encode()).hexdigest()[:12]
    print(f"studio-health-watch digest={digest}")
    print(f"prev_overall={prev.get('overall', 'none')} now_overall={sig['overall']}")
    print(blob)


if __name__ == "__main__":
    main()