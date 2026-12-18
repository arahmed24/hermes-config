#!/usr/bin/env python3
"""apple_order_watch — Apple order #W1637015823 status watcher (M5 Ultra Mac Studio).

Cron --monitor-script. Prints a STABLE categorical snapshot of the order page:
status step (Processing / Preparing to Ship / Shipped / Delivered), arrival
window, trade-in state. Any transition => digest change => agent runs and
pings Asif.

Fetch path: curl with a mobile Safari UA. Apple's guest order page intermittently
serves a "Page Not Found" stub (seen 2026-12-10: first load 200, later loads 404/541).
On stub detection we escalate ONCE to headless Chromium (playwright, mobile UA,
real click on the page) — if that also fails, report a stable 'source_error'
token (never overwrite last-known-good with an error page).

Printed output is a pure function of the categorical projection — no timestamps,
no volatile bytes. Verify byte-stability with two consecutive runs before scheduling.
"""
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 "
      "Mobile/15E148 Safari/604.1")
URL = "https://www.apple.com/xc/us-edu/vieworder/W1637015823/asifrahmed@icloud.com"
ORDER = "W1637015823"
PY = str(Path.home() / ".hermes" / "hermes-agent" / "venv" / "bin" / "python3.11")
STATE = Path.home() / ".hermes" / "cron" / "apple-order-watch-state.json"
SCRATCH = Path.home() / ".hermes" / "cache" / "scratch"

# Status ladder, in order. First match wins.
STEPS = ["Order Placed", "Processing", "Preparing to Ship", "Shipped", "Delivered"]


def curl_fetch(url=URL, timeout=30):
    r = subprocess.run(["curl", "-sL", "-A", UA, "--max-time", str(timeout), url],
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def headless_fetch(url=URL, timeout=90):
    """Playwright mobile-UA render; returns body text or '' on failure."""
    script = SCRATCH / "apple_order_headless.py"
    script.write_text(
        "import asyncio, sys\n"
        "from playwright.async_api import async_playwright\n"
        f"URL = {url!r}\n"
        f"UA = {UA!r}\n"
        "async def run():\n"
        "    async with async_playwright() as p:\n"
        "        b = await p.chromium.launch(channel='chrome', headless=True,\n"
        "            args=['--no-sandbox','--disable-blink-features=AutomationControlled'])\n"
        "        ctx = await b.new_context(user_agent=UA, locale='en-US',\n"
        "            viewport={'width':430,'height':932}, is_mobile=True, has_touch=True)\n"
        "        pg = await ctx.new_page()\n"
        "        try:\n"
        "            await pg.goto(URL, wait_until='domcontentloaded', timeout=60000)\n"
        "            await pg.wait_for_timeout(6000)\n"
        "            print(await pg.inner_text('body'))\n"
        "        except Exception as e:\n"
        "            print(f'ERR {type(e).__name__}', file=sys.stderr)\n"
        "        finally:\n"
        "            await b.close()\n"
        "asyncio.run(run())\n"
    )
    try:
        r = subprocess.run([PY, str(script)], capture_output=True, text=True,
                           timeout=timeout)
        return r.stdout if r.returncode == 0 else ""
    except Exception:
        return ""


def is_stub(body):
    """True when the body is Apple's 404/541 stub or a bot wall, not the order page.

    Apple's guest order page flaps between 200 and 404/541 stubs (seen
    2026-12-10). A stub is a SOURCE FAILURE, never a parsed state — the
    caller maps it to the stable 'source_error' token so the digest does
    not flip on every flap.
    """
    if not body or len(body) < 800:
        return True
    if ORDER in body:
        return False
    return True  # order# absent => not the order page


def strip_tags(raw):
    h = re.sub(r"<(script|style).*?</\1>", "", raw, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", h)
    t = t.replace("&nbsp;", " ").replace("&amp;", "&").replace("&#8217;", "'")
    return re.sub(r"\s+", " ", t)


def extract(text):
    """Categorical projection of the order page. Pure function of stable signals."""
    s = {}
    # Which step is in progress? Apple marks the current step "(In Progress)".
    step = ""
    for st in STEPS:
        if f"{st} (In Progress)" in text:
            step = st
            break
    s["status"] = step or "unknown"
    # Arrival window, e.g. "Arrives Mar 12 - Mar 19"
    m = re.search(r"Arrives\s+([A-Za-z]+\s+\d{1,2})\s*-\s*([A-Za-z]+\s+\d{1,2})", text)
    s["arrival"] = f"{m.group(1)} - {m.group(2)}" if m else "n/a"
    # Trade-in state
    if "Pending Shipment" in text:
        s["trade_in"] = "pending_shipment"
    elif "Instant trade-in credit" in text:
        s["trade_in"] = "credited"
    else:
        s["trade_in"] = "n/a"
    s["credit"] = "yes" if "Instant trade-in credit" in text else "no"
    return s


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
    body = curl_fetch()
    source = "curl"
    if is_stub(body):
        source = "headless"
        body = headless_fetch()
    if is_stub(body):
        # Source failure — report a stable token; keep last-known-good in state.
        # Cap the streak so the digest stops changing after 3 consecutive errors.
        n = st.get("error_streak", 0) + 1
        st["error_streak"] = n
        save_state(st)
        blob = json.dumps({"status": "source_error", "streak": min(n, 3)}, sort_keys=True)
        digest = hashlib.sha1(blob.encode()).hexdigest()[:12]
        print(f"apple-order-watch digest={digest}")
        print(f"source={source} fetch_errors=1")
        print(blob)
        return

    text = strip_tags(body)
    sig = extract(text)
    sig["source"] = source
    sig["ts"] = int(time.time())
    st = {"error_streak": 0, "last": sig}
    save_state(st)
    # Digest over the categorical projection only (no ts — volatile byte).
    proj = {k: v for k, v in sig.items() if k != "ts"}
    blob = json.dumps(proj, sort_keys=True)
    digest = hashlib.sha1(blob.encode()).hexdigest()[:12]
    print(f"apple-order-watch digest={digest}")
    print(f"source={source} fetch_errors=0")
    print(blob)


if __name__ == "__main__":
    main()