#!/usr/bin/env python3
"""Plug-in solar market watcher — multi-vendor availability/price monitor.

Tracks the US plug-in solar battery space (the NJ balcony-solar build
Asif is choosing between):

  A. EcoFlow US (Shopify JSON, reliable):
     - products/stream-ultra      (1.92 kWh, $1,399)  — current model
     - products/stream-ultra-x    (3.84 kWh)          — next-gen, not yet in US store
  B. Zendure US (Shopify products.json catalog):
     - SolarFlow Kit (sold out $3,932) + any future SolarFlow/AB2000/Hub/Hyper SKUs
  C. Amazon (SearXNG snippets — Amazon bot-walls direct fetches; SearXNG
     result snippets carry the live price/availability):
     - "EcoFlow Stream Ultra X"  (US kit listing, currently unavailable)
     - "Hoymiles HiBattery 1920" (the DIY-build battery)
  D. Anker US (SearXNG snippets — ankersolix.com is not Shopify):
     - Solarbank 4 Pro / Solarbank Max AC — US launch = green light
  E. Hoymiles US site (direct fetch — the HiBattery is EU-only 230V today;
     a 120V US launch is the single most likely upcoming change):
     - any new /us/hibattery* product page (caught by link scan + probes)
     - the HiBattery landing promo on the US home / HiFlow Pro pages
     - prices/stock phrases on the US HiFlow Pro page

Signals per source: stock phrases, prices, product titles, and (for the
EcoFlow pages) spec constants (battery kWh, on-grid W, UL1741).

The cron layer hashes this output; identical bytes => agent run is
suppressed (zero cost, zero noise). Any real change => the agent runs and
decides whether to ping Asif.

Offline-safe: per-source failure is reported with a streak counter, so a
persistent outage of any one source becomes visible when its bytes change.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

STATE = Path.home() / ".hermes" / "cron" / "stream-ultra-watcher-state.json"
HEADCHECK = Path.home() / ".hermes" / "scripts" / "headless_json_fetch.py"

STOCK_PHRASES = [
    "In Stock", "in stock", "Out of Stock", "out of stock",
    "Available Now", "available now", "Currently unavailable", "currently unavailable",
    "Coming Soon", "coming soon", "Pre-Order", "pre-order",
    "Notify Me", "notify me", "Sold Out", "sold out",
    "Back in Stock", "back in stock", "Buy Now", "Add to Cart",
    "Available for Order", "available for order",
]

# SearXNG queries for the non-Shopify sources
SEARX = "https://searx.tranquillo.casa/search"
SEARX_QUERIES = {
    "amazon_ultra_x": "amazon EcoFlow \"Stream Ultra X\" price OR \"in stock\" OR unavailable",
    "amazon_hibattery": "Amazon Hoymiles HiBattery 1920 price OR stock",
    "anker_us_solarbank": "ankersolix.com US Solarbank 4 Pro OR \"Solarbank Max\" buy",
}


def run(*args, timeout=30):
    r = subprocess.run([*args, "--max-time", str(timeout)],
                       capture_output=True, text=True)
    return r.stdout


def headless_fetch(url, timeout=55):
    """Headless-browser fallback for bot-walled endpoints.

    Returns the response body text; "EMPTY" when the page came back
    empty (a genuine 404 — the server was reached and has no product);
    "" when the fetch itself failed.

    (2026-10-30: the old call went through run(), which appends a curl
    --max-time flag — the helper treated those as extra URLs and the
    caller read line[-1] (the bogus '55' line), so the fetched JSON was
    silently discarded. Call subprocess directly with a real timeout
    and match the output line by URL.)
    """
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


def fetch(url, timeout=30):
    return run("curl", "-sL", "-A", UA, url, timeout=timeout)


def is_rate_limited_body(raw):
    """Cloudflare rate-limit stub (2026-10-30: us.ecoflow.com and
    us.zendure.com served the 18-byte 'local_rate_limited' body to curl
    for hours — not a JS-challenge page, so the marker sniff in
    fetch_json missed it, and too small for the >2KB headless gate, so
    it surfaced as a one-tick 'error: parse' flap). Genuine 404s for
    not-yet-listed products are smaller (<10 bytes / empty), so a tiny
    non-JSON body with a rate-limit signature is a bot wall, not a
    product state — escalate to the browser path, which passes."""
    if not raw or len(raw) > 200:
        return False
    low = raw.lower()
    return ("local_rate_limited" in low or "rate limit" in low
            or "too many requests" in low)


def fetch_json(url, timeout=30):
    """Fetch a JSON endpoint; if curl gets walled by a bot challenge
    (Cloudflare "Verifying your connection" / 403), retry through the
    headless Chromium shell, which passes the JS challenge.

    Returns the response body as text, or "" when both paths fail.
    (2026-10-04: us.ecoflow.com and us.zendure.com started challenging
    curl intermittently — the challenge page is HTML, not JSON, which
    used to surface as a one-tick "error: parse" false flap. The
    fallback keeps the projection bytes identical whether curl or
    the browser path wins.)
    """
    raw = fetch(url, timeout=timeout)
    if raw and raw.lstrip()[:1] in ("{", "["):
        return raw
    # Only escalate to the browser on a genuine bot-challenge page — not on
    # every non-JSON reply (a real 404 / tiny body is a valid "not listed"
    # state and must NOT cost a ~45s headless launch every tick).
    low = (raw or "")[:4000].lower()
    is_challenge = any(m in low for m in
                       ("verifying your connection", "just a moment",
                        "cf-mitigated", "checking your browser",
                        "please verify you are a human", "cloudflare"))
    if is_challenge or is_rate_limited_body(raw):
        body = headless_fetch(url, timeout=timeout + 25)
        if body and body != "EMPTY":
            return body
    return raw or ""


def strip_tags(raw):
    h = re.sub(r"<(script|style).*?</\1>", "", raw, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", h)
    t = t.replace("&nbsp;", " ").replace("&amp;", "&").replace("&#39;", "'")
    return re.sub(r"\s+", " ", t)


def extract_page(text):
    s = {}
    s["stock_phrases"] = sorted(p for p in STOCK_PHRASES if p in text)
    s["prices"] = sorted(set(re.findall(r"\$[\d][\d,]*", text)))
    s["kwh"] = sorted(set(re.findall(r"\d+\.\d+\s?kWh", text)))
    s["product_names"] = sorted(set(re.findall(r"STREAM\s+([A-Za-z0-9 ]{2,25})", text)))
    s["ul1741"] = "UL1741" in text
    s["ieee1547"] = "1547" in text
    return s


def extract_ecoflow_product(handle):
    """Fetch a Shopify product JSON from the US EcoFlow store."""
    url = f"https://us.ecoflow.com/products/{handle}.json"
    raw = fetch_json(url)
    if not raw or len(raw) < 10:
        return {"status": "not_listed"}  # normal state: product not yet in US store
    try:
        p = json.loads(raw).get("product", {})
    except Exception:
        # Non-JSON body on a product endpoint = a bot wall that slipped past
        # the marker sniff in fetch_json (observed 2026-10-20: one-tick
        # "error: parse" flap on stream-ultra). Small bodies are genuine
        # 404/not-listed — but those were already caught above — EXCEPT the
        # tiny Cloudflare rate-limit stubs, which must also escalate (2026-10-30).
        # One bounded headless retry (the browser passes the JS challenge); if
        # that also fails, keep the parse error so a persistent wall stays
        # visible.
        p = None
        if len(raw) > 2000 or is_rate_limited_body(raw):
            body = headless_fetch(url, timeout=55)
            if body == "EMPTY":
                # The browser reached the store and got an empty/404 page:
                # the product really isn't listed — not a wall (2026-10-30:
                # stream-ultra-x flapped parse<->not_listed per tick).
                return {"status": "not_listed"}
            if body:
                try:
                    p = json.loads(body).get("product", {})
                except Exception:
                    p = None
        if p is None:
            return {"error": "parse"}
    if not p:
        return {"status": "not_listed"}
    out = {
        "title": p.get("title"),
        "vendor": p.get("vendor"),
        "variants": [
            {
                "title": v.get("title"),
                "price": v.get("price"),
                "available": v.get("available"),
            }
            for v in (p.get("variants") or [])
        ],
    }
    body = strip_tags(json.dumps(p.get("body_html") or ""))
    out["stock_phrases"] = sorted(x for x in STOCK_PHRASES if x in body)
    out["kwh"] = sorted(set(re.findall(r"\d+\.\d+\s?kWh", body)))
    return out


def extract_zendure():
    """Zendure US full catalog (Shopify products.json)."""
    url = "https://us.zendure.com/products.json?limit=250"
    raw = fetch_json(url)
    try:
        prods = json.loads(raw).get("products", [])
    except Exception:
        return {"error": "parse"}
    keep = []
    for p in prods:
        t = (p.get("title") or "")
        if any(k in t.lower() for k in
               ["solarflow", "ab2000", "hyper", "hub", "solar bank", "solarbank"]):
            v = (p.get("variants") or [{}])[0]
            keep.append({
                "title": t,
                "price": v.get("price"),
                "available": v.get("available"),
            })
    keep.sort(key=lambda x: (x["title"] or ""))
    return {"total_products": len(prods), "relevant": keep}


def extract_searx(key, query):
    """SearXNG JSON — for Amazon/Anker where direct fetches are walled.

    SearXNG is NON-deterministic (different ASINs/domains/order each call),
    so we do NOT hash the raw rows. We hash a normalized AGGREGATE:
      - how many matching product pages exist
      - the union of stock phrases and prices seen across them
    That stays stable while the same product is in the same state, and flips
    only when the state genuinely changes (in-stock<->unavailable, a price
    appears, a new distinct listing appears, a US page shows up).
    """
    url = SEARX + "?q=" + query.replace(" ", "%20").replace("\"", "%22") + "&format=json"
    raw = run("curl", "-s", "-m", "25", url)
    try:
        d = json.loads(raw)
    except Exception:
        return {"error": "parse"}

    def non_us_mirror(u):
        # Segment-based locale filter: the locale is the FIRST path segment
        # after the host (index 1), so a bare "/uk" homepage AND "/uk/..."
        # sub-paths are both excluded (the old substring "/uk/" missed the
        # bare homepage and flapped us_listings). US pages (no locale segment)
        # and bare root are untouched.
        path = u.split("://", 1)[-1].split("/")
        first_seg = path[1] if len(path) > 1 else ""
        return first_seg in ("uk", "de", "ca", "eu", "fr", "it", "es", "pt",
                             "nl", "pl", "be", "at", "ch", "czech")

    rows = []
    for r in (d.get("results") or []):
        u = (r.get("url") or "").lower()
        title = r.get("title") or ""
        content = (r.get("content") or "")
        hay = (title + " " + content).lower()
        match = False
        if key in ("amazon_ultra_x", "amazon_hibattery"):
            # US marketplace only (a US buyer can only act on amazon.com).
            # EXACT host match — a substring test on "amazon.com" wrongly
            # accepts amazon.com.be / .mx / .tr / .au, whose snippets mention
            # "STREAM Ultra X" in "customers also bought" blurbs and flipped
            # us_listings 0->1 with no real US listing (2026-12-10).
            # Product keyword required so we don't match unrelated listings.
            host = u.split("://", 1)[-1].split("/", 1)[0]
            if host in ("amazon.com", "www.amazon.com", "smile.amazon.com") \
                    and "/dp/" in u:
                match = ("stream ultra" in hay) if key == "amazon_ultra_x" \
                        else ("hibattery" in hay)
        else:
            # US ankersolix product/collection pages only. Excluded:
            #  - non-US locale mirrors (UK/DE/CA/EU/... — segment-based, so a
            #    bare locale homepage like ankersolix.com/uk is excluded too);
            #  - support.* / service.* subdomain pages (spec/knowledge pages
            #    that appear and disappear between SearXNG runs, no price/
            #    stock — they flap us_listings without a real US launch);
            #  - the BARE US root (ankersolix.com/): it carries "Solarbank"
            #    in its title because multiple product families are promoted
            #    on it, but SearXNG returns it non-deterministically (0->1
            #    flap observed 2026-10-08) and its snippet has no per-listing
            #    price/stock — a launch needs a real product page.
            path = u.split("://", 1)[-1].split("/")
            first_seg = path[1] if len(path) > 1 else ""
            if ("ankersolix.com" in u and "support." not in u
                    and "service." not in u and "/s/" not in u
                    and first_seg not in ("",)
                    and not non_us_mirror(u)):
                match = "solarbank" in hay
        if match:
            rows.append({
                "url": r.get("url")[:120],
                "stock": sorted(x for x in STOCK_PHRASES if x in hay),
                "prices": sorted(set(re.findall(r"\$[\d][\d,]*", hay))),
            })

    seen = {}
    for x in rows:
        seen[x["url"]] = x
    rows = sorted(seen.values(), key=lambda x: (x["url"], x["stock"], x["prices"]))
    rows = rows[:8]

    # Normalized, hash-stable projection (union across the matched pages).
    union_stock = sorted({s for x in rows for s in x["stock"]})
    union_prices = sorted({p for x in rows for p in x["prices"]})
    stable = {
        "us_listings": len(rows),
        "stock": union_stock,
        "prices": union_prices,
    }
    return {"stable": stable, "rows": rows}


def extract_hoymiles_us():
    """Hoymiles US site — watch for a US HiBattery launch.

    The HiBattery 1920/4020 are EU-only (230V) for now. Hoymiles put a
    HiBattery landing promo on their US site in July 2026, so a US product
    page going live is the key signal. We track:
      - every /us/hibattery* link referenced from US pages (new link = launch)
      - a set of probed candidate product URLs (404 today; 200 = page live)
      - hi-mention counts on the US home / HiFlow Pro pages (promo changes)
      - prices + stock phrases on the US HiFlow Pro page
    """
    base = "https://www.hoymiles.com"
    us_pages = ["/us", "/us/hiflowpro.html"]
    candidates = [
        "/us/hibattery.html", "/us/hibattery-1920-ac.html",
        "/us/hibattery-1920.html", "/us/hibattery-4020-ac.html",
        "/us/hibattery-4020.html", "/us/products/hibattery-1920-ac.html",
        "/us/products/hibattery-4020-ac.html",
    ]
    out = {"pages": {}, "live_product_pages": [], "probe_200": []}
    all_links = set()
    for path in us_pages:
        raw = fetch(base + path)
        if not raw:
            continue
        low = raw.lower()
        hib_n = low.count("hibattery")
        out["pages"][path] = {
            "hib_mentions": hib_n,
            "stock": sorted(p for p in STOCK_PHRASES if p in low),
            "prices": sorted(set(re.findall(r"\$[\d][\d,]*", low))),
        }
        all_links.update(re.findall(r'href="([^"]*hibattery[^"]*)"', low))
    # resolve any same-site hibattery links found on US pages
    for href in all_links:
        u = (href if href.startswith("http") else base + href)[:120]
        if "/us/" in u.lower():
            out["live_product_pages"].append(u)
    # probe candidate product URLs: status flip 404 -> 200 is the trigger.
    # One curl call returns "<code> <body>" so we can tell a real page from
    # their 404 HTML in a single request.
    for path in candidates:
        res = run("curl", "-s", "-w", "\\n%{http_code}", "-A", UA,
                  "-m", "20", "-L", base + path)
        parts = res.split("\n")
        code = parts[-1].strip() if len(parts) >= 2 else ""
        body = "\n".join(parts[:-1])
        if code in ("200", "301", "302") and body and "404" not in body[:2000].lower():
            out["probe_200"].append(path)
    out["live_product_pages"].sort()
    out["probe_200"].sort()
    return out


def main() -> str:
    try:
        streaks = json.loads(STATE.read_text())
        if not isinstance(streaks, dict):  # v1 state was a bare int — migrate
            streaks = {}
    except Exception:
        streaks = {}

    signals, failures = {}, 0

    # A. EcoFlow US store
    for key, handle in [("ecoflow_ultra", "stream-ultra"),
                        ("ecoflow_ultra_x", "stream-ultra-x")]:
        try:
            signals[key] = extract_ecoflow_product(handle)
            streaks[key] = 0
        except Exception as e:
            failures += 1
            streaks[key] = streaks.get(key, 0) + 1
            signals[key] = {"error": type(e).__name__}

    # B. Zendure US
    try:
        signals["zendure"] = extract_zendure()
        streaks["zendure"] = 0
    except Exception as e:
        failures += 1
        streaks["zendure"] = streaks.get("zendure", 0) + 1
        signals["zendure"] = {"error": type(e).__name__}

    # C+D. SearXNG-backed (Amazon, Anker)
    for key, q in SEARX_QUERIES.items():
        try:
            signals[key] = extract_searx(key, q)
            streaks[key] = 0
        except Exception as e:
            failures += 1
            streaks[key] = streaks.get(key, 0) + 1
            signals[key] = {"error": type(e).__name__}

    # E. Hoymiles US site
    try:
        signals["hoymiles_us"] = extract_hoymiles_us()
        streaks["hoymiles_us"] = 0
    except Exception as e:
        failures += 1
        streaks["hoymiles_us"] = streaks.get("hoymiles_us", 0) + 1
        signals["hoymiles_us"] = {"error": type(e).__name__}

    total = 2 + 1 + len(SEARX_QUERIES) + 1
    if failures == total:
        try:
            STATE.parent.mkdir(parents=True, exist_ok=True)
            STATE.write_text(json.dumps(streaks))
        except Exception:
            pass
        return f"offline: all {total} sources failed (streaks={streaks})"

    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(streaks))
    except Exception:
        pass

    # Build the hash-stable projection: SearXNG sources contribute only their
    # normalized `stable` block (rows are volatile); Shopify sources contribute
    # their full (deterministic) payload.
    proj = {}
    for k, v in signals.items():
        if "stable" in v:
            proj[k] = v["stable"]
        else:
            proj[k] = v
    blob = json.dumps(proj, sort_keys=True)
    digest = hashlib.sha1(blob.encode()).hexdigest()[:12]
    return "\n".join([f"plugin-solar-watcher digest={digest}",
                      f"failures={failures}/{total}",
                      json.dumps(proj, sort_keys=True)])


if __name__ == "__main__":
    print(main())
