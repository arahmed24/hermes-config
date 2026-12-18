#!/usr/bin/env python3
"""Apple M5 Ultra Mac Studio watcher — cheap monitor for the cron job.

Scrapes Apple's Mac Studio store page + the Aug 2026 newsroom release for
the M5 Ultra machine: pre-order/availability status, memory configs
(128/256/512GB), chip specs, and pricing. Prints a STABLE (timestamp-free)
fingerprint of that state.

The cron layer hashes this output; identical bytes => the agent run is
suppressed (zero cost, zero noise). Any real change (pre-order opens/closes,
256GB config appears, price moves, the late-October 512GB note lands, a
ship date appears) => the agent runs and decides whether to ping Asif.

Offline-safe: on fetch failure it reports a stable offline marker with the
consecutive-failure count so a persistent outage becomes visible once the
bytes change.
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

PAGES = {
    "mac_studio_store": "https://www.apple.com/mac-studio/",
    "newsroom": ("https://www.apple.com/newsroom/2026/08/"
                 "apple-introduces-m6-and-m5-ultra-for-a-big-leap-in-performance-and-ai-compute/"),
}

STATE = Path.home() / ".hermes" / "cron" / "m5ultra-watcher-state.json"


def fetch(url, timeout=30):
    r = subprocess.run(["curl", "-sL", "-A", UA, "--max-time", str(timeout), url],
                       capture_output=True, text=True)
    return r.stdout


def strip_tags(raw):
    h = re.sub(r"<(script|style).*?</\1>", "", raw, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", h)
    t = t.replace("&nbsp;", " ").replace("&amp;", "&")
    return re.sub(r"\s+", " ", t)


def main() -> str:
    fail = 0
    try:
        fail = int(STATE.read_text().strip())
    except Exception:
        pass

    signals = {}
    fetch_errors = 0
    for name, url in PAGES.items():
        try:
            raw = fetch(url)
            if not raw or len(raw) < 500:
                raise RuntimeError("empty/short response")
            signals[name] = _extract(strip_tags(raw))
        except Exception as e:
            fetch_errors += 1
            signals[name] = {"error": type(e).__name__}

    if fetch_errors == len(PAGES):
        fail += 1
        try:
            STATE.parent.mkdir(parents=True, exist_ok=True)
            STATE.write_text(str(fail))
        except Exception:
            pass
        return f"offline: all {len(PAGES)} pages failed (streak={fail})"

    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text("0")
    except Exception:
        pass

    blob = json.dumps(signals, sort_keys=True)
    digest = hashlib.sha1(blob.encode()).hexdigest()[:12]
    return "\n".join([f"m5ultra-watcher digest={digest}",
                      f"fetch_errors={fetch_errors}",
                      json.dumps(signals, sort_keys=True)])


def _extract(text):
    # Drop Apple's rotating "More from Apple Newsroom" sidebar (3 latest
    # article teasers with today's date). It changes DAILY and is unrelated
    # to the watched machine — its dates were the only thing flipping the
    # digest (2026-09-29: Sept 29 sidebar items replaced Sept 18/21/22 ones
    # for zero change to the M5 Ultra state). The block sits between
    # "More from Apple Newsroom" and "direct from Apple." and nothing we
    # extract lives inside it.
    text = re.sub(r"More from Apple Newsroom.*?direct from Apple\.",
                  " ", text, flags=re.S)
    s = {}
    # chips
    s["has_m5_ultra"] = "M5 Ultra" in text
    s["has_m5_max"] = "M5 Max" in text
    # memory configs (unified memory, not storage) — look at phrasing
    mem = set()
    for m in re.finditer(r"(\d{2,3})\s?GB(?:\s|&nbsp;)?(?:unified memory|of memory|memory option|of unified memory)", text):
        mem.add(m.group(1) + "GB")
    if not mem:
        for m in re.finditer(r"(\d{2,3})\s?GB\s+unified memory", text):
            mem.add(m.group(1) + "GB")
    s["mem_configs"] = sorted(mem)
    # explicit 256GB/512GB mentions
    s["mentions_256gb"] = bool(re.search(r"256\s?GB", text))
    s["mentions_512gb"] = bool(re.search(r"512\s?GB", text))
    # the "512GB memory option for M5 Ultra coming late October" note
    s["note_512gb_late_october"] = "512GB memory option for M5 Ultra" in text
    # availability language
    for phrase in ["Pre-order", "pre-order", "Order", "Available", "Coming",
                   "notify me", "Notify me", "in stock", "Ships"]:
        if phrase in text:
            s.setdefault("phrases", set()).add(phrase)
    s["phrases"] = sorted(s.get("phrases", []))
    # "starting at" / "from" prices near Mac Studio or M5
    prices = set()
    for m in re.finditer(r"(?:starting at|from)\s?(\$[\d,]+)", text):
        prices.add(m.group(1))
    s["starting_prices"] = sorted(prices)
    # ship / availability dates
    dates = set()
    for m in re.finditer(r"(September|October|Nov|November|Dec|December|January)\s?\d{0,2},?\s?202[6-9]", text):
        dates.add(re.sub(r"\s+", " ", m.group(0)))
    s["dates"] = sorted(dates)
    return s


if __name__ == "__main__":
    print(main())
