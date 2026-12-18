#!/usr/bin/env python3
"""Control Tower client — used by Arthur's cron jobs (on the Mac).

Usage:
  tower.py state
  tower.py ingest <json-file>
  tower.py comment <signal-key> "text"     (posts as arthur)

Reads TOWER_URL, TOWER_KEY from ~/.hermes/secrets/tower.env
"""
import json, os, sys, urllib.request

def load_env():
    p = os.path.expanduser("~/.hermes/secrets/tower.env")
    env = {}
    if os.path.exists(p):
        for line in open(p):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k] = v
    return env

def req(method, path, body=None, key=None):
    e = load_env()
    url = e.get("TOWER_URL", "").rstrip("/") + path
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, method=method)
    r.add_header("Content-Type", "application/json")
    if key:
        r.add_header("X-Tower-Key", key)
    with urllib.request.urlopen(r, timeout=20) as resp:
        return json.loads(resp.read())

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "state"
    e = load_env()
    if cmd == "state":
        print(json.dumps(req("GET", "/api/state"), indent=1, default=str))
    elif cmd == "ingest":
        body = json.load(open(sys.argv[2]))
        print(json.dumps(req("POST", "/api/ingest", body, key=e.get("TOWER_KEY"))))
    elif cmd == "comment":
        st = req("GET", "/api/state")
        card = next((c for sec in ("alerts", "inbox", "archive")
                     for c in st[sec] if c["signal"] == sys.argv[2]), None)
        if not card:
            print("no card for", sys.argv[2]); sys.exit(1)
        print(json.dumps(req("POST", f"/api/cards/{card['id']}/comments",
                             {"author": "arthur", "text": sys.argv[3]},
                             key=e.get("TOWER_KEY"))))
    elif cmd == "chat":
        print(json.dumps(req("POST", "/api/chat",
                             {"author": "arthur", "text": sys.argv[2]},
                             key=e.get("TOWER_KEY"))))
    else:
        print(__doc__); sys.exit(1)
