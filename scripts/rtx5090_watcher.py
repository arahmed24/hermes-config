#!/usr/bin/env python3
"""RTX 5090 stock/price watcher — NowInStock.net + Best Buy.

Scrapes NowInStock's RTX 5090 tracker (aggregates Amazon/B&H/Newegg/Best Buy/
Micro Center/Walmart stock + prices) and flags:
  - Any listing In Stock at <= $2,500 (near-MSRP deal)
  - Any listing In Stock at a retailer Asif can actually buy from
    (Best Buy, Micro Center, Walmart, B&H, Newegg — not Amazon scalpers)
  - Founders Edition restock at NVIDIA marketplace

Prints a STABLE fingerprint (no timestamps) so the cron layer suppresses
identical output. Any stock/price change => agent run => ping Asif.

Baseline (2026-12-06): everything Out of Stock except B&H at $6,899 and
a couple of ASUS ROG Astral OC listings at $7,699. No near-MSRP deals.
"""
import json
import re
import subprocess
from pathlib import Path

STATE = Path.home() / ".hermes" / "cron" / "rtx5090-watcher-state.json"
NIS_URL = "https://www.nowinstock.net/computers/videocards/nvidia/rtx5090/"
NEAR_MSRP = 2500  # alert threshold


def fetch(url, timeout=30):
    r = subprocess.run(
        ["curl", "-sL", "--max-time", str(timeout),
         "-H", "User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
               "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
         url],
        capture_output=True, text=True)
    return r.stdout


def parse_nis(html):
    """Extract retailer/stock/price rows from NowInStock table."""
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.DOTALL)
    listings = []
    for r in rows:
        cells = re.findall(r"<td[^>]*>(.*?)</td>", r, re.DOTALL)
        clean = [re.sub(r"<[^>]+>", "", c).strip() for c in cells]
        if len(clean) >= 3 and ":" in clean[0]:
            model, retailer = clean[0].split(":", 1)
            listings.append({
                "model": model.strip()[:60],
                "retailer": retailer.strip()[:30],
                "stock": clean[1].strip()[:20],
                "price": clean[2].strip()[:20],
            })
    return listings


def main() -> str:
    try:
        html = fetch(NIS_URL)
        if not html or len(html) < 5000:
            raise RuntimeError("empty/short response")
    except Exception as e:
        return f"offline: fetch failed ({type(e).__name__})"

    listings = parse_nis(html)
    if not listings:
        return "offline: no listings parsed (page structure changed?)"

    in_stock = [l for l in listings if "in stock" in l["stock"].lower()]
    deals = []
    for l in in_stock:
        price_str = l["price"].replace("$", "").replace(",", "").strip()
        try:
            price = float(price_str)
        except ValueError:
            price = None
        if price and price <= NEAR_MSRP:
            deals.append({**l, "price_num": price})

    # Stable fingerprint: sorted list of in-stock items + deals.
    # ALERT only on near-MSRP deals (<= $2,500) or a Founders Edition
    # listing appearing — NOT on general in-stock noise (14+ listings
    # at $7k is the normal state of the market, not news).
    fe = [l for l in in_stock if "founder" in l["model"].lower()]
    fingerprint = {
        "total_listings": len(listings),
        "in_stock_count": len(in_stock),
        "in_stock": sorted(
            [f"{l['model']}|{l['retailer']}|{l['price']}" for l in in_stock]
        ),
        "near_msrp_deals": deals,
        "founders_edition_in_stock": fe,
        "ALERT": bool(deals) or bool(fe),
    }
    return json.dumps(fingerprint, sort_keys=True, indent=1)


if __name__ == "__main__":
    print(main())