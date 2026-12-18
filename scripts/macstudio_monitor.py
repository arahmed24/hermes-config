#!/usr/bin/env python3
"""macstudio_monitor — stable snapshot of Mac Studio pricing signals.

Cron --monitor-script (Mon/Thu 09:00). Prints the CURRENT snapshot as stable
bytes (the hash gate suppresses the agent run when unchanged); prev/latest
pairs are persisted to the state file for the agent's diff read.

Lists are SORTED before snapshotting: Slickdeals re-sorts its search page
between runs, so page-order capture produced reorder-only false-positive
diffs (seen 2026-09-24, 2026-10-22). Sorting makes the bytes depend only on
set membership + text, not on upstream ordering."""
import html
import json
import os
import re
import urllib.request

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
DATA = os.path.expanduser("~/.hermes/scripts/data")
STATE = os.path.join(DATA, "macstudio-monitor-state.json")


def http_get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def refurb_units():
    out = []
    try:
        raw = http_get("https://www.apple.com/shop/refurbished/mac/mac-studio")
    except Exception as e:
        return [f"(apple-refurb-ERR {type(e).__name__}{getattr(e, 'code', '')})"]
    for m in re.finditer(r'"name"\s*:\s*"((?:Refurbished )?Mac Studio[^"]*)"', raw):
        t = html.unescape(m.group(1))
        if re.fullmatch(r"Mac Studio \(\d{4}\)\s*", t):  # year-only filter facet, not a unit
            continue
        if t not in out:
            out.append(t[:120])
    for m in re.finditer(r'(Mac Studio[^<]{0,90}?)\s*—?\s*\$([0-9,]+)', raw):
        line = f"{m.group(1).strip()[:80]} ${m.group(2)}"
        if line not in out:
            out.append(line)
    return sorted(out)[:12] or ["(no-refurb-units)"]


def slickdeals_threads():
    out = []
    try:
        raw = http_get("https://slickdeals.net/search?q=mac+studio")
    except Exception as e:
        return [f"(slickdeals-ERR {type(e).__name__}{getattr(e, 'code', '')})"]
    for m in re.finditer(r'title="([^"]*[Mm]ac [Ss]tudio[^"]{5,120})"', raw):
        t = html.unescape(m.group(1))
        if t not in out:
            out.append(t[:130])
        if len(out) >= 10:
            break
    # sort: Slickdeals page order changes between runs (reorder-only false positives)
    return sorted(out)[:10] or ["(no-slickdeals-threads)"]


def apple_store():
    out = []
    try:
        raw = http_get("https://www.apple.com/shop/buy-mac/mac-studio")
    except Exception as e:
        return [f"(apple-store-ERR {type(e).__name__}{getattr(e, 'code', '')})"]
    # Per-variant launch prices in the configurator JSON (e.g.
    # "m5max-18-32":{"amount":2499.00}). The old plain-text "M5 Max ... $NNN"
    # regex never matched the buy page, so the 2026-09-22 M5 launch slipped by.
    for m in re.finditer(r'"(m[345](?:max|ultra)-\d+-\d+)"\s*:\s*\{"amount":\s*([0-9]+)', raw):
        line = f"{m.group(1)} ${m.group(2)}"
        if line not in out:
            out.append(line)
    # Availability footers, e.g. "512GB memory option for M5 Ultra coming late October"
    for m in re.finditer(r'"footer":"([^"]*coming[^"]*)"', raw):
        line = "note: " + html.unescape(m.group(1))
        if line not in out:
            out.append(line)
    # sort: configurator JSON key order is not stable across page revisions
    return sorted(out)[:10] or ["(no-new-gen-listings-yet)"]


def load():
    try:
        return json.load(open(STATE))
    except Exception:
        return {}


def main():
    os.makedirs(DATA, exist_ok=True)
    latest = {
        "refurb": refurb_units(),
        "slickdeals": slickdeals_threads(),
        "apple_store": apple_store(),
    }
    prev = load().get("latest")
    json.dump({"prev": prev, "latest": latest}, open(STATE, "w"), indent=1)
    print(json.dumps(latest, sort_keys=True, ensure_ascii=False))


if __name__ == "__main__":
    main()
