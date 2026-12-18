#!/usr/bin/env python3
"""Watcher: Sonoff SNWF-06P24 (Matter-over-Wi-Fi, 24 GHz radar presence sensor).

The FCC filing hit in early Sept 2026; product first published on sonoff.tech
2026-10-28 (launched 2026-11-24/25, $24.90, alerted Asif 2026-11-25).
Still watches for price/availability/listing changes: sonoff.tech search +
new-products collection for the SNWF-06P24 handle.

Output is a pure function of categorical tokens (per availability-watchers
skill): results-count band + sorted product-handle list. Never exact prices,
never timestamps. Fires only when the digest changes (hash-suppressed at the
cron layer).

2026-11-28 self-heal fix: sonoff.tech sits behind Cloudflare and intermittently
serves a JS-challenge page to plain curl. The old parser read a walled search
page as "0 results found" + no handles -> the digest flipped to the NOT-LISTED
state for one tick (a false delisting; seen 2026-11-24 and 2026-11-28 while the
product page was live the whole time). Now:
  * challenge/rate-limit marker sniff on every fetch;
  * walled search page -> escalate to headless Chromium (headless_json_fetch.py)
    and parse the rendered "N results for" header for the count;
  * search page with a count but no product links (headless renders a thin
    shell) -> fetch Shopify /search/suggest.json for the exact handles
    (token-filtered, so the fuzzy sibling SNZB-06P24 can't leak in);
  * a body that is STILL walled after escalation is a source failure ("n/a"),
    never a parsed zero;
  * the new-collection grid is client-side rendered, so a headless capture has
    no product links at all -- a walled new-collection fetch reports "n/a"
    (source unavailable) instead of a bogus empty match list.
  * 2026-11-30: after the launch alert was delivered (2026-11-25), the
    new-collection grid's server-rendered membership flaps per edge-cache
    version -- the SNWF handle was present in one fetch and absent in four
    consecutive fetches minutes later. Flap in BOTH directions = false-fire
    class. The grid carried no forward signal (launch consumed), so the
    digest now carries a source-HEALTH token for the new-collection page
    ("ok"/"n/a") instead of membership; delisting detection stays with the
    search source.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"
TARGET = "SNWF-06P24"
TOKEN = TARGET.replace("-", "").lower()

SEARCH_URL = f"https://sonoff.tech/search?q={TARGET}"
NEW_URL = "https://sonoff.tech/collections/new-collection"
SUGGEST_URL = (
    "https://sonoff.tech/search/suggest.json"
    f"?q={TARGET}&resources%5Btype%5D=product&resources%5Blimit%5D=10"
)
HEADCHECK = os.path.expanduser("~/.hermes/scripts/headless_json_fetch.py")

CHALLENGE_MARKERS = (
    "verifying your connection", "just a moment", "cf-mitigated",
    "checking your browser", "cf-chl", "please verify you are a human",
)
RATE_LIMIT_MARKERS = ("local_rate_limited", "rate limit", "too many requests")


def curl(url: str, timeout: int = 30) -> str:
    try:
        r = subprocess.run(
            ["curl", "-sL", "--max-time", str(timeout), "-A", UA, url],
            capture_output=True, text=True, timeout=timeout + 15,
        )
        return r.stdout or ""
    except Exception:
        return ""


def is_wall_body(raw: str) -> bool:
    """Cloudflare JS-challenge page or rate-limit stub."""
    low = (raw or "")[:4000].lower()
    if any(m in low for m in CHALLENGE_MARKERS):
        return True
    # Tiny non-HTML body with a rate-limit signature (sonoff.tech has served
    # the 18-byte 'local_rate_limited' stub for hours at a stretch).
    if raw and len(raw) <= 200 and any(m in low for m in RATE_LIMIT_MARKERS):
        return True
    return False


def headless_fetch(url: str, timeout: int = 55) -> str:
    """Headless-Chromium fallback for bot-walled endpoints (same pattern as
    stream_ultra_watcher: direct subprocess call, match output line by URL).
    Returns the body text, "EMPTY" for a genuine empty/404 response, "" for
    any fetch failure (helper missing, timeout, challenge not passed)."""
    if not os.path.exists(HEADCHECK):
        return ""
    try:
        r = subprocess.run([sys.executable, str(HEADCHECK), url],
                           capture_output=True, text=True,
                           timeout=timeout + 10)
    except Exception:
        return ""
    for line in (r.stdout or "").strip().splitlines():
        parts = line.split("\t", 1)
        if len(parts) == 2 and parts[0] == url \
                and not parts[1].startswith("ERR:"):
            return parts[1]
    return ""


def robust_body(url: str) -> tuple:
    """curl, escalating through a bot wall to headless.
    Returns (body, walled) where walled=True means the final body still
    carries wall markers (or the fetch itself failed)."""
    raw = curl(url)
    if not is_wall_body(raw):
        return raw, False
    h = headless_fetch(url)
    if h and h != "EMPTY" and not is_wall_body(h):
        return h, False
    return (raw or h or ""), True


def handles_from(html: str) -> list:
    return sorted(set(
        h for h in re.findall(r"/products/([a-z0-9-]+)", html, re.I)
        if TOKEN in h.replace("-", "").replace("sonoff", "").lower()
    ))


def suggest_handles() -> list:
    """Shopify /search/suggest.json: exact handle source when the search
    page (especially the headless-rendered shell) carries a result count but
    no /products/ links. Token-filtered so fuzzy siblings (SNZB-06P24
    Zigbee) can't leak in."""
    raw, walled = robust_body(SUGGEST_URL)
    if walled or not raw:
        return []
    try:
        prods = json.loads(raw)["resources"]["results"]["products"]
    except Exception:
        return []
    return sorted(set(
        p.get("handle") or "" for p in prods
        if p.get("handle") and TOKEN in (p.get("handle") or "").replace("-", "").lower()
    ))


def search_signals() -> dict:
    raw, walled = robust_body(SEARCH_URL)
    if walled or not raw or len(raw) < 1000:
        # Still walled (or fetch failed): unknown, NOT a parsed zero.
        return {"status": "fetch_failed"}
    sig = {"results_found": 0, "handles": []}
    m = re.search(r"<title>Search:\s*(\d+)\s+results? found", raw, re.I)
    if m:
        sig["results_found"] = int(m.group(1))
    else:
        # Headless-rendered search page: no <title>, but the results header
        # is in the markup ("3 results for \"SNWF-06P24\"").
        m2 = re.search(r"(\d+)\s+results?\s+for", raw, re.I)
        if m2:
            sig["results_found"] = int(m2.group(1))
    handles = handles_from(raw)
    if not handles and sig["results_found"] > 0:
        handles = suggest_handles()
    sig["handles"] = handles
    return sig


def new_collection_signals() -> dict:
    raw, walled = robust_body(NEW_URL)
    if walled or not raw or len(raw) < 1000:
        # The grid is client-side rendered: a headless capture has no product
        # links at all, so escalation cannot recover them. A walled fetch is
        # "source unavailable", never a bogus "no match".
        return {"status": "fetch_failed"}
    # 2026-11-30: grid membership flaps per edge-cache version (handle present
    # in one fetch, absent in the next, minutes apart) and the launch alert
    # was already delivered 2026-11-25 -- no forward signal, so report source
    # health only, not membership.
    return {"status": "ok"}


def band(n: int) -> str:
    # Low-end counts are fuzzy-search noise: sonoff.tech's search matches the
    # sibling SNZB-06P24 (Zigbee) on the shared "06P24" token, so the raw count
    # flaps 1<->2<->3 with no change to the watched product. Collapse 1-9 to a
    # single token so that flap cannot flip the digest. The real signal (which
    # SNWF handles appear) lives in the stable handle lists; a true 0<->listed
    # transition is still distinguished ("0" vs "1+").
    if n <= 0:
        return "0"
    return "1+" if n < 10 else "10+"


def main() -> None:
    fetch_errors = 0
    search = search_signals()
    new = new_collection_signals()
    for sig in (search, new):
        if sig.get("status") == "fetch_failed":
            fetch_errors += 1

    out = {
        "search_count_band": band(search["results_found"])
        if search.get("status") != "fetch_failed"
        else "n/a",
        "search_handles": search.get("handles", [])
        if search.get("status") != "fetch_failed"
        else [],
        "new_collection_status": "ok"
        if new.get("status") == "ok"
        else "n/a",
    }
    payload = json.dumps(out, sort_keys=True)
    digest = hashlib.sha1(payload.encode()).hexdigest()[:12]
    print(f"digest={digest}")
    print(f"fetch_errors={fetch_errors}")
    print(payload)


if __name__ == "__main__":
    main()
