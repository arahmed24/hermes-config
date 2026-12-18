#!/usr/bin/env python3
"""MiniMax M4 open-weights release watcher.

Watches the MiniMaxAI HuggingFace org for any new model repo (the official
open-weights drop lands there first), plus a global search for M4 uploads
elsewhere. Prints a STABLE (timestamp-free) fingerprint; the cron layer
suppresses identical bytes. Any new repo => agent run => ping Asif.

Baseline as of 2026-12-06: MiniMaxAI org has 24 models, latest is
MiniMax-M3 (Nov 2026). No M4 anywhere on HF.
"""
import json
import subprocess
from pathlib import Path

STATE = Path.home() / ".hermes" / "cron" / "minimax-m4-watcher-state.json"

# Known-good baseline: model ids in the MiniMaxAI org at watcher creation.
BASELINE_IDS = {
    "MiniMaxAI/MiniMax-H3", "MiniMaxAI/MiniMax-H3-Image", "MiniMaxAI/MiniMax-H3-Image-PE",
    "MiniMaxAI/MiniMax-M2", "MiniMaxAI/MiniMax-M2.1", "MiniMaxAI/MiniMax-M2.5",
    "MiniMaxAI/MiniMax-M2.7", "MiniMaxAI/MiniMax-M3", "MiniMaxAI/MiniMax-M3.1-Flash",
    "MiniMaxAI/MiniMax-M3-MXFP8", "MiniMaxAI/MiniMax-Music3",
    "MiniMaxAI/MiniMax-M1-40k-hf", "MiniMaxAI/MiniMax-M1-80k-hf", "MiniMaxAI/MiniMax-M1-40k",
    "MiniMaxAI/MiniMax-M1-80k", "MiniMaxAI/MiniMax-Text-01-hf", "MiniMaxAI/MiniMax-Text-01",
    "MiniMaxAI/MiniMax-VL-01", "MiniMaxAI/SynLogic-32B", "MiniMaxAI/SynLogic-7B",
    "MiniMaxAI/SynLogic-Mix-3-32B", "MiniMaxAI/VTP-Large-f16d64", "MiniMaxAI/VTP-Base-f16d64",
    "MiniMaxAI/VTP-Small-f16d64",
}


def curl_json(url, timeout=30):
    r = subprocess.run(["curl", "-s", "--max-time", str(timeout), url],
                       capture_output=True, text=True)
    return json.loads(r.stdout) if r.stdout.strip() else None


def main() -> str:
    signals = {}
    errors = 0

    # 1) Official MiniMaxAI org — any repo not in baseline = new release.
    try:
        data = curl_json("https://huggingface.co/api/models?author=MiniMaxAI&limit=100&sort=lastModified")
        if data is None:
            raise RuntimeError("empty")
        ids = {m.get("id", "") for m in data}
        new = sorted(ids - BASELINE_IDS)
        gone = sorted(BASELINE_IDS - ids)
        signals["official_org"] = {"total": len(ids), "new_repos": new, "removed": gone}
    except Exception as e:
        errors += 1
        signals["official_org"] = {"error": type(e).__name__}

    # 2) Global search for M4 (official or quantized/converted uploads).
    try:
        data = curl_json("https://huggingface.co/api/models?search=MiniMax-M4&limit=30&sort=lastModified")
        if data is None:
            raise RuntimeError("empty")
        hits = sorted(m.get("id", "") for m in data)
        signals["m4_search"] = {"count": len(hits), "repos": hits[:30]}
    except Exception as e:
        errors += 1
        signals["m4_search"] = {"error": type(e).__name__}

    if errors == len(signals):
        return f"offline: all sources failed ({errors})"

    # Flag-worthy: anything new from the official org, or any M4 repo anywhere.
    interesting = bool(signals.get("official_org", {}).get("new_repos")) or \
                  bool(signals.get("m4_search", {}).get("count"))
    signals["ALERT"] = interesting
    return json.dumps(signals, sort_keys=True, indent=1)


if __name__ == "__main__":
    print(main())