#!/usr/bin/env python3
"""12kW hybrid inverter trio price watcher (SunGold / SRNE / Eco-Worthy).

Watches the three 12kW split-phase hybrid inverters Asif is comparing for
the home battery system, across their main US stores:

  A. SunGold SGS-12K18MAX  (12kW, 48V, 200A whole-home)
     - offgridsource.com, offgridstores.com, offgridselection.com, freedomroom.com
       (all Shopify product .json endpoints)
  B. SRNE HEBP-PRO 12kW  (HEBP48120U240-Pro, sold as Hysolis)
     - hysolis.com (Shopify product .json, vendor's own store;
       theeverythingdepot listing retired 404, genicostore unreachable)
  C. Eco-Worthy Synch 12KP  (12kW split-phase, 550V PV, dual MPPT)
     - eco-worthy.com (Shopify product .json, direct from vendor)

The cron layer hashes this output: identical bytes => agent run suppressed
(zero cost, zero noise). Prices are banded in $50 steps (categorical) so
sub-$50 jitter and page chrome can never flip the digest; the waking agent
re-fetches exact prices when it decides to alert. Per-source failures map to
a fixed "n/a" token (byte-stable through outages). If EVERY source fails,
one offline line is emitted with a streak counter.

No timestamps, no exact prices, no volatile fields in output.
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path

BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

STATE = Path.home() / ".hermes" / "cron" / "inverter-trio-watcher-state.json"

# model -> source name -> url  (Shopify .json unless noted)
SOURCES = {
    "sungold_sgs-12k18max": {
        "offgridsource": "https://offgridsource.com/products/sungold-power-12kw-48v-all-in-one-hybrid-solar-inverter-whole-home-backup-200a-sgs-12k18max.json",
        "offgridstores": "https://offgridstores.com/products/sungoldpower-12kw-48v-all-in-one-hybrid-inverter.json",
        "offgridselection": "https://offgridselection.com/products/sungold-power-12kw-48v-all-in-one-hybrid-solar-inverter-whole-home-backup-200a-sgs-12k18max-sgs-12k18max.json",
        "freedomroom": "https://freedomroom.com/products/sun-gold-power-12000w-48v-all-in-one-hybrid-solar-inverter.json",
    },
    "srne_hebp_pro_12kw": {
        "hysolis": "https://hysolis.com/products/hebp48120u240-pro.json",
    },
    "ecoworthy_synch_12kp": {
        "direct": "https://www.eco-worthy.com/products/eco-worthy-synch-12kp-split-phase-solar-hybrid-inverter-48vdc-to-120vac-240vac-13200w-550v-pv-input.json",
    },
}


def curl(url, max_time=15):
    # Bot-protection on these Shopify stores is intermittent and UA-sensitive:
    # during BFCM 2026 it started 403ing "Verifying your connection" on the
    # browser-impersonating UA while still serving plain curl. Try the default
    # UA first, fall back to the browser UA if the body is not JSON.
    last = ""
    for ua in (None, BROWSER_UA):
        cmd = ["curl", "-sL", "--max-time", str(max_time)]
        if ua:
            cmd += ["-A", ua]
        cmd.append(url)
        try:
            r = subprocess.run(cmd, capture_output=True, text=True,
                               timeout=max_time + 15)
        except Exception:
            continue
        last = r.stdout or ""
        if last.lstrip()[:1] in "{[":
            return last
    return last


def shopify_price(body):
    """Return the inverter-unit price from a Shopify product .json body.

    Prefers an 'Inverter Only' variant when several variants exist (bundles
    inflate the number); otherwise the minimum variant price. None on failure.
    """
    if not body or body.lstrip()[:1] not in "{[":
        return None
    try:
        d = json.loads(body)
    except Exception:
        return None
    if isinstance(d, dict) and "product" in d:
        d = d["product"]
    variants = d.get("variants") or []
    if not variants:
        p = d.get("price")
        return float(p) if p not in (None, "", 0, "0.0") else None
    def price_of(v):
        try:
            return float(v.get("price"))
        except (TypeError, ValueError):
            return None
    prices = [p for p in (price_of(v) for v in variants)
              if p and p > 0]
    if not prices:
        return None
    inv_only = [price_of(v) for v in variants
                if price_of(v) and (v.get("title") or "").lower().find("inverter only") >= 0]
    return min(inv_only) if inv_only else min(prices)


def fetch_source(url):
    return shopify_price(curl(url))


def band(price):
    lo = int(price // 50) * 50
    return f"${lo}-{lo + 50}"


def load_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {"streak": 0}


def save_state(st):
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(st))
    except Exception:
        pass


def main():
    st = load_state()
    results = {}
    fetch_errors = 0
    n_sources = 0
    for model, srcs in sorted(SOURCES.items()):
        per = {}
        prices = []
        for name in sorted(srcs):
            n_sources += 1
            p = fetch_source(srcs[name])
            if p is None:
                fetch_errors += 1
                per[name] = "n/a"
            else:
                per[name] = band(p)
                prices.append(p)
        results[model] = {
            "sources": per,
            "best": band(min(prices)) if prices else "n/a",
        }

    total_failed = sum(
        1 for m in results.values() for v in m["sources"].values() if v == "n/a")

    blob = json.dumps({"models": results, "fetch_errors": fetch_errors},
                      sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha1(blob.encode()).hexdigest()[:12]

    if total_failed == n_sources:
        st["streak"] = st.get("streak", 0) + 1
        print(f"offline: all {n_sources} sources failed (streak={st['streak']})")
        save_state(st)
        return
    st["streak"] = 0
    save_state(st)

    print(f"digest={digest}")
    print(f"fetch_errors={fetch_errors}")
    print(blob)


if __name__ == "__main__":
    main()
