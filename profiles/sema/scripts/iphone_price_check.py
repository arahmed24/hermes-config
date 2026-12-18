#!/usr/bin/python3
"""Refurb iPhone price monitor (Back Market UK). MONITOR-SCRIPT mode.
Output is hash-stable: identical when nothing changed, so the cron agent
only wakes on real price changes (or first-run baseline).
State kept in iphone_price_state.json next to this script.
"""
import json
import os
import re
import sys
from playwright.sync_api import sync_playwright

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
PROFILE = "/tmp/phone-profile"
LIST_URL = "https://www.backmarket.co.uk/en-gb/l/iphone/aabc736a-cb66-4ac0-a3b7-0f449781ed39"
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "iphone_price_state.json")

# Models we track the best (lowest) price for; keys are normalised model names.
TRACKED = [
    "iPhone 17 Pro Max", "iPhone 17 Pro", "iPhone 17",
    "iPhone 16 Pro Max", "iPhone 16 Pro", "iPhone 16 Plus", "iPhone 16", "iPhone 16e",
    "iPhone 15 Pro Max", "iPhone 15 Pro", "iPhone 15 Plus", "iPhone 15",
    "iPhone 14 Pro Max", "iPhone 14 Pro", "iPhone 14 Plus", "iPhone 14",
    "iPhone 13 Pro Max", "iPhone 13 Pro", "iPhone 13 mini", "iPhone 13",
    "iPhone 12 Pro Max", "iPhone 12 Pro", "iPhone 12 mini", "iPhone 12",
    "iPhone 11 Pro Max", "iPhone 11 Pro", "iPhone 11",
    "iPhone XR", "iPhone SE (2022)", "iPhone SE (2020)",
]

MODEL_RE = re.compile(
    r"^iPhone\s+(SE \((?:2020|2022)\)|\d{2}(?:\s?(?:Pro(?: Max)?|Plus|mini))?)\b")


def norm_model(name: str) -> str:
    m = MODEL_RE.match(name)
    if not m:
        return None
    return "iPhone " + re.sub(r"\s+", " ", m.group(1))


def scrape() -> dict:
    p = sync_playwright().start()
    try:
        ctx = p.chromium.launch_persistent_context(
            PROFILE,
            executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            headless=True,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
            user_agent=UA,
            locale="en-GB",
            viewport={"width": 1440, "height": 3000},
        )
        page = ctx.pages[0]
        page.goto(LIST_URL, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(9000)
        for _ in range(6):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(1200)
        data = page.evaluate("""() => {
          const out = [];
          const anchors = Array.from(document.querySelectorAll('a[href*="/p/iphone"]'));
          const seen = new Set();
          for (const a of anchors) {
            let node = a;
            for (let i = 0; i < 6 && node; i++) {
              node = node.parentElement;
              if (!node) break;
              const pr = node.innerText.match(/£\\s?([0-9,]+)(\\.\\d{2})?/);
              if (pr) {
                const name = a.innerText.replace(/\\s+/g, ' ').trim();
                if (name && name.length > 5 && !seen.has(name)) {
                  seen.add(name);
                  out.push({ name: name.slice(0, 90), price: pr[0].replace('£', '').trim() });
                }
                break;
              }
            }
          }
          return out;
        }""")
        ctx.close()
    finally:
        p.stop()
    if not data:
        raise RuntimeError("no product cards parsed")
    best = {}
    for d in data:
        m = norm_model(d["name"])
        if not m:
            continue
        try:
            price = float(re.sub(r"[^0-9.]", "", d["price"]))
        except ValueError:
            continue
        if m not in best or price < best[m]:
            best[m] = price
    if not best:
        raise RuntimeError("no prices parsed")
    return best


def main():
    prev = {}
    if os.path.exists(STATE_FILE):
        try:
            prev = json.load(open(STATE_FILE))
        except Exception:
            prev = {}

    best = scrape()
    json.dump(best, open(STATE_FILE, "w"), sort_keys=True, indent=1)

    tracked_now = {m: best[m] for m in TRACKED if m in best}

    if not prev:
        # Same shape as steady state so tick-2+ with no changes is hash-identical.
        out = {
            "baseline": False,
            "changed": [],
            "tracked": tracked_now,
        }
    else:
        prev_tracked = {k: v for k, v in prev.items() if k in TRACKED}
        changed = []
        for m in sorted(set(tracked_now) | set(prev_tracked)):
            old = prev_tracked.get(m)
            new = tracked_now.get(m)
            if old is None:
                changed.append({"model": m, "old": None, "new": new})
            elif new is None:
                changed.append({"model": m, "old": old, "new": None})
            elif old != new:
                changed.append({"model": m, "old": old, "new": new})
        out = {"baseline": False, "changed": changed, "tracked": tracked_now}

    print(json.dumps(out, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        # stable error output: transient failures shouldn't re-fire every week with new text
        print(json.dumps({"error": "scrape_failed: " + str(e)[:120]}))
        sys.exit(0)
