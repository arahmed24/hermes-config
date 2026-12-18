#!/usr/bin/env python3
"""NJ multi-family opportunity watcher (Asif: high cap rate + growth, Essex/commuter corridor).

SearXNG (LAN, JSON) queries for FRESH for-sale multifamily listings in the target
corridors. Prints a byte-stable digest of NEW listings since the last run (60-day
dedupe window persisted in state). Dedupes on MLS# when present (cross-broker
syndication of the same property), else normalized URL. Rentals/leases excluded.

Prints:
  digest=<sha1[:12]>
  fetch_errors=<n>
  {"new": N, "total_seen": M, "fresh": [{k,t,s,u,p?}], "offline": <int>}
"""
import hashlib
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import date, timedelta

SEARXNG = "https://searx.tranquillo.casa/search"
STATE = os.path.expanduser("~/.hermes/cron/nj-multifamily-watcher-state.json")
WINDOW_DAYS = 60

# (query, corridor-tag). Focus: Essex County + NJ/Philadelphia + NYC commuter corridor.
QUERIES = [
    ('"2 family" OR "4 family" OR "duplex" ironbound newark new jersey for sale', "ironbound"),
    ('"2 family" OR "3 family" OR "4 family" "journal square" jersey city for sale', "journal_sq"),
    ('multi family home for sale harrison OR union city OR west new york new jersey', "harrison"),
    ('"2 family" OR "duplex" OR "multi family" essex county new jersey for sale', "essex"),
    ('"2 family" OR "4 family" irvington OR montclair OR nutley new jersey for sale', "essex2"),
]

# broker/MLS/broker-site domains worth surfacing (SearXNG news/forums filtered out)
KEEP_DOMAINS = (
    "zillow.com", "redfin.com", "realtor.com", "homes.com",
    "coldwellbanker.com", "corcoran.com", "compass.com", "sothebysrealty.com",
    "trulia.com", "remax.com", "homesnap.com", "realbuzz.com", "point2homes.com",
    "longferris.com", "molina", "njrealtors", "mlsnj", "njsaveahome",
    "weichert.com", "kellerwilliams", "corcoran", "realty", "broker",
)
# multifamily signal in title/snippet
MF_HINTS = (
    "2 family", "3 family", "4 family", "2-family", "3-family", "4-family",
    "2-6 family", "duplex", "triple decker", "tri-plex", "tri plex", "multiplex",
    "multi family", "multifamily", "two family", "three family", "four family",
)
# rental/lease signals -> exclude (this is a BUY watch)
RENT_HINTS = (
    "for rent", "for lease", "to rent", "to lease", "rental", "apartments for",
    "monthly rent", "rent $", "leasing",
)
# category/search-page URL paths -> exclude (they re-rank forever; only
# individual property detail pages are actionable "new listing" signals)
CATEGORY_PATHS = (
    "/type-multi", "multi-family-homes-for-sale", "/duplex", "tri-plex",
    "/2-family", "2-family-house", "/real-estate", "realestateandhomes-search",
    "realestateandhomes-detail-search", "/homes-for-sale", "city/", "/state/",
    "/neighborhood/", "/zipcode/", "/minorcivildivision/", "/journal-square-neighborhood",
    "-att/", "pending-listings",
)
# a specific property detail: MLS# in blob OR "123 Street, City" pattern in title
STREET_RE = re.compile(r"\b\d{1,4}[A-Za-z]?\s+[A-Z][A-Za-z'-]*\s+(?:St|Ave|Rd|Way|Blvd|Ln|Dr|Pl|Ct|Ter|Pkwy|Hwy)\b")


def ssearch(q):
    url = SEARXNG + "?" + urllib.parse.urlencode(
        {"q": q, "format": "json", "time_range": "month"})
    req = urllib.request.Request(url, headers={"User-Agent": "hermes-watcher/1.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)


def mls_key(title, content, url=""):
    m = re.search(r"MLS[#\s:]+([A-Za-z0-9]{4,12})", title + " " + content, re.I)
    if m:
        return "MLS" + m.group(1).upper()
    # Realtor.com detail URLs embed the regional MLS id: ..._M59680-82798
    m2 = re.search(r"/(M\d{3,6}-\d+)\b", url)
    if m2:
        return m2.group(1).upper()
    return None


def price_band(text):
    """Return a coarse price band token from a snippet, if a price is present.
    Banded (not exact) so snippet churn can't flip the hash."""
    m = re.search(r"\$([\d,]{5,9})\b", text)
    if not m:
        return None
    v = int(m.group(1).replace(",", ""))
    if v < 100000:  # likely a rent or noise
        return None
    band = (v // 50000) * 50000  # $50k buckets
    return f"${band // 1000}k-{(band + 50000) // 1000}k"


def main():
    today = date.today().isoformat()
    seen = {}
    try:
        seen = json.load(open(STATE)).get("seen", {})
    except Exception:
        pass
    cutoff = (date.today() - timedelta(days=WINDOW_DAYS)).isoformat()
    seen = {k: v for k, v in seen.items() if v >= cutoff}

    entries = {}
    fetch_errors = 0
    for query, tag in QUERIES:
        try:
            data = ssearch(query)
        except Exception:
            fetch_errors += 1
            continue
        for res in data.get("results", []):
            url = (res.get("url") or "").strip()
            title = (res.get("title") or "").strip()
            content = (res.get("content") or "").strip()
            dom = url.split("/")[2] if "://" in url else ""
            if not any(k in dom for k in KEEP_DOMAINS):
                continue
            blob_low = (title + " " + content).lower()
            if not any(h in blob_low for h in MF_HINTS):
                continue
            if any(h in blob_low for h in RENT_HINTS):
                continue
            # only actionable individual-property signals: skip category/search pages
            path = urllib.parse.urlparse(url).path
            if any(c in path for c in CATEGORY_PATHS):
                continue
            mls = mls_key(title, content, url)
            has_street = bool(STREET_RE.search(title))
            if not (mls or has_street):
                continue  # a multi-family page with no specific property
            # dedupe key: MLS# if present else normalized URL path
            k = mls or urllib.parse.urljoin(
                url, urllib.parse.urlparse(url).netloc + path)
            if k not in entries:
                e = {"k": k, "t": title[:110], "s": dom, "u": url}
                p = price_band(title + " " + content)
                if p:
                    e["p"] = p
                entries[k] = e

    fresh = [e for k, e in entries.items() if k not in seen]
    for e in fresh:
        seen[e["k"]] = today
    fresh.sort(key=lambda e: (e["s"], e["t"]))
    json.dump({"seen": seen}, open(STATE, "w"))

    blob = json.dumps({"n": len(fresh), "m": len(seen),
                       "f": [[e["t"], e["s"], e.get("p")] for e in fresh]},
                     sort_keys=True)
    print(f"digest={hashlib.sha1(blob.encode()).hexdigest()[:12]}")
    print(f"fetch_errors={fetch_errors}")
    print(json.dumps({"new": len(fresh), "total_seen": len(seen),
                      "fresh": fresh,
                      "offline": 1 if fetch_errors == len(QUERIES) else 0},
                     sort_keys=True))


if __name__ == "__main__":
    main()
