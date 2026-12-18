#!/usr/bin/env python3
"""ai_model_monitor — stable snapshot of OpenRouter's model list.

Cron --monitor-script (daily 07:00). Prints the CURRENT snapshot as stable
bytes (hash gate suppresses the agent run when unchanged); prev/latest pairs
are persisted to the state file for the agent's diff read.

Snapshot = total model count + the full sorted :free list + models created
in the last 7 days. (The 7-day set rolls naturally as items age out — a
pure addition to that list is the 'new model' signal the agent should treat
as news; a change that is only aging-out is noise the agent ignores.)"""
import json
import os
import urllib.request
from datetime import datetime, timezone

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
DATA = os.path.expanduser("~/.hermes/scripts/data")
STATE = os.path.join(DATA, "ai-model-monitor-state.json")


def load():
    try:
        return json.load(open(STATE))
    except Exception:
        return {}


def main():
    os.makedirs(DATA, exist_ok=True)
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/models", headers={"User-Agent": UA})
    data = json.load(urllib.request.urlopen(req, timeout=30))["data"]
    free, new7 = [], []
    for m in data:
        mid = m.get("id", "")
        p = m.get("pricing") or {}
        if float(p.get("prompt") or 0) == 0 and float(p.get("completion") or 0) == 0:
            free.append(mid)
        created = m.get("created")
        if created:
            try:
                age_days = (datetime.now(timezone.utc) -
                            datetime.fromtimestamp(created, tz=timezone.utc)).days
                if age_days <= 7:
                    new7.append(f"{mid} (day {age_days})")
            except Exception:
                pass
    latest = {
        "total": len(data),
        "free": sorted(free),
        "new7": sorted(new7),
    }
    prev = load().get("latest")
    json.dump({"prev": prev, "latest": latest}, open(STATE, "w"), indent=1)
    print(json.dumps(latest, sort_keys=True, ensure_ascii=False))


if __name__ == "__main__":
    main()
