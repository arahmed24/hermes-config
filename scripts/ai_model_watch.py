#!/usr/bin/env python3
"""ai_model_watch — diff OpenRouter model list against last snapshot.

Prints a compact change report (new :free models, new frontier models, price
cuts) to stdout. No output changes = first run (prints full baseline summary).
The cron agent reads this and composes the daily brief.

Usage: python3 ai_model_watch.py
State: ~/.hermes/scripts/data/ai_model_watch/last.json
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

STATE_DIR = os.path.expanduser("~/.hermes/scripts/data/ai_model_watch")
STATE = os.path.join(STATE_DIR, "last.json")
API = "https://openrouter.ai/api/v1/models"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"

FRONTIER_PREFIXES = (
    "openai/", "anthropic/", "google/", "deepseek/", "moonshotai/", "z-ai/",
    "x-ai/", "alibaba/", "qwen", "meta-llama/", "mistralai/", "nvidia/",
    "minimax/",
)


def fetch():
    req = urllib.request.Request(API, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def main():
    data = fetch()["data"]
    now = datetime.now(timezone.utc)
    models = {}
    for m in data:
        mid = m.get("id", "")
        p = m.get("pricing") or {}
        models[mid] = {
            "prompt": p.get("prompt"),
            "completion": p.get("completion"),
            "created": m.get("created"),
            "name": m.get("name"),
        }
    os.makedirs(STATE_DIR, exist_ok=True)
    prev = {}
    if os.path.exists(STATE):
        try:
            prev = json.load(open(STATE))["models"]
        except Exception:
            prev = {}
    json.dump(
        {"ts": now.isoformat(), "models": models}, open(STATE, "w"), indent=1
    )

    if not prev:
        free = sorted(m for m in models if not models[m]["prompt"] and not models[m]["completion"])
        print(f"BASELINE: {len(models)} models on OpenRouter; {len(free)} free:")
        for mid in free[-15:]:
            print(f"  - {mid}")
        return

    new_models = [m for m in models if m not in prev]
    free_new = [m for m in new_models if not models[m]["prompt"] and not models[m]["completion"]]
    frontier_new = [m for m in new_models if m.lower().startswith(FRONTIER_PREFIXES)]
    price_cuts = []
    for m, cur in models.items():
        if m in prev and cur["prompt"] != prev[m]["prompt"]:
            price_cuts.append((m, prev[m]["prompt"], cur["prompt"]))
    removed = [m for m in prev if m not in models]

    out = [f"OpenRouter: {len(models)} models ({len(new_models)} new since last run, {len(removed)} removed)"]
    if free_new:
        out.append(f"NEW FREE MODELS ({len(free_new)}):")
        out += [f"  - {m}" for m in free_new[:10]]
    if frontier_new:
        out.append(f"NEW FRONTIER/LAB MODELS ({len(frontier_new)}):")
        out += [f"  - {m}" for m in frontier_new[:10]]
    if price_cuts:
        out.append(f"PRICE CHANGES ({len(price_cuts)}):")
        for m, old, new in price_cuts[:10]:
            out.append(f"  - {m}: ${old} -> ${new} (per 1M prompt)")
    if removed:
        out.append(f"REMOVED ({len(removed)}): " + ", ".join(removed[:10]))
    if not (free_new or frontier_new or price_cuts or removed):
        out.append("No new models, no price changes since last run.")
    print("\n".join(out))


if __name__ == "__main__":
    main()
