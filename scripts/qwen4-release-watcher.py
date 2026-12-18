#!/usr/bin/env python3
"""Qwen4 open-weight release watcher (Qwen HuggingFace org + QwenLM GitHub org).

Watches for the open-weight Qwen4 family (27B, Coder, Flash, ...) landing in:
  1. HuggingFace org `Qwen`  — model ids whose second segment starts with
     "Qwen4" (e.g. Qwen/Qwen4-27B). This is the canonical weights location
     for Ollama/llama.cpp pulls.
  2. GitHub org `QwenLM`     — repos matching Qwen4* (model/code repos are
     created at release).

Qwen4-Max is a CLOSED API model (no open weights) and will never appear here;
a match in either source is by definition an open-weight release.

The cron layer hashes this output: identical bytes => agent run suppressed
(zero cost, zero noise). Output is a pure function of the categorical
projection (sorted id/repo lists + 27B flag) — no timestamps, no download
counts, no volatile fields. Per-source failures map to fixed tokens; if
EVERY source fails, one offline line is emitted with a streak counter.
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

STATE = Path.home() / ".hermes" / "cron" / "qwen4-release-watcher-state.json"

HF_URL = ("https://huggingface.co/api/models"
          "?author=Qwen&limit=100&sort=lastModified")
GH_URL = ("https://api.github.com/orgs/QwenLM/repos"
          "?per_page=100&sort=pushed&direction=desc")


def curl(url, max_time=25):
    try:
        r = subprocess.run(
            ["curl", "-sL", "--max-time", str(max_time), "-A", UA, url],
            capture_output=True, text=True, timeout=max_time + 15)
        return r.stdout or ""
    except Exception:
        return ""


def hf_qwen4_models(body):
    """Sorted list of official Qwen HF model ids starting with 'Qwen4'.

    Exact-token filter on the second segment: matches Qwen4-27B but never
    Qwen3.8-* / Qwen-4B / qwen4b-style noise.
    """
    if not body or body.lstrip()[:1] != "[":
        return None
    try:
        items = json.loads(body)
    except Exception:
        return None
    out = []
    for m in items:
        mid = m.get("id") or ""
        second = mid.split("/", 1)[1] if "/" in mid else mid
        if second.startswith("Qwen4"):
            out.append(mid)
    return sorted(set(out))


def gh_qwen4_repos(body):
    """Sorted list of QwenLM repo names matching Qwen4* (Qwen4-27B style).

    Regex qwen4[-_] (case-insensitive) avoids matching 'qwen-4B' style
    names of the Qwen3-4B family.
    """
    if not body or body.lstrip()[:1] != "[":
        return None
    try:
        items = json.loads(body)
    except Exception:
        return None
    out = []
    for r in items:
        name = r.get("name") or ""
        if re.search(r"qwen4[-_]", name, re.IGNORECASE):
            out.append(name)
    return sorted(set(out))


def main():
    hf_body = curl(HF_URL)
    gh_body = curl(GH_URL)

    hf_models = hf_qwen4_models(hf_body)
    gh_repos = gh_qwen4_repos(gh_body)

    fetch_errors = 0
    if hf_models is None:
        fetch_errors += 1
        hf_models = []
    if gh_repos is None:
        fetch_errors += 1
        gh_repos = []

    # Persistent offline streak (only when EVERY source failed)
    if fetch_errors == 2:
        streak = 0
        if STATE.exists():
            try:
                streak = int(json.loads(STATE.read_text()).get("streak", 0))
            except Exception:
                streak = 0
        streak += 1
        STATE.write_text(json.dumps({"streak": streak}))
        print(f"offline: all {2} sources failed (streak={streak})")
        return
    if STATE.exists():
        try:
            STATE.unlink()
        except Exception:
            pass

    signals = {
        "gh_qwen4_repos": gh_repos,
        "hf_has_27b": any("27b" in m.lower() for m in hf_models),
        "hf_qwen4_models": hf_models,
    }
    canonical = json.dumps(signals, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha1(canonical.encode()).hexdigest()[:12]

    print(f"digest={digest}")
    print(f"fetch_errors={fetch_errors}")
    print(canonical)


if __name__ == "__main__":
    main()
