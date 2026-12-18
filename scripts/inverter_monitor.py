#!/usr/bin/env python3
"""inverter_monitor — stable snapshot of inverter-ban market state.

Cron --monitor-script (weekdays 08:00). Prints the CURRENT snapshot as stable
bytes (hash gate suppresses the agent run when unchanged); prev/latest pairs
are persisted to the state file for the agent's diff read.

Primary price source: stockanalysis.com API (keyless, reliable from this IP).
Fallback: Yahoo v8 chart API (UA + Referer)."""
import base64
import json
import os
import re
import time
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
DATA = os.path.expanduser("~/.hermes/scripts/data")
STATE = os.path.join(DATA, "inverter-monitor-state.json")


def http_get(url, timeout=20, referer=None):
    headers = {"User-Agent": UA}
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def stockanalysis_price(sym):
    try:
        body = json.loads(http_get(f"https://stockanalysis.com/api/quotes/s/{sym}"))["data"]
        p = body.get("p")
        if p is None:
            return f"{sym}=n/a"
        chg = body.get("cp")
        chg_s = f"({chg:+.2f}%)" if isinstance(chg, (int, float)) else ""
        return f"{sym}=${p:.2f}{chg_s}"
    except Exception as e:
        return f"{sym}=ERR-SA({type(e).__name__}{getattr(e, 'code', '')})"


def yahoo_price(sym):
    try:
        d = json.loads(http_get(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1d&interval=1d",
            referer="https://finance.yahoo.com/"))
        m = d["chart"]["result"][0]["meta"]
        p, pc = m.get("regularMarketPrice"), m.get("chartPreviousClose")
        if p is None:
            return f"{sym}=n/a"
        chg = f"({(p - pc) / pc * 100:+.1f}%)" if pc else ""
        return f"{sym}=${p:.2f}{chg}"
    except Exception as e:
        return f"{sym}=ERR-YH({type(e).__name__}{getattr(e, 'code', '')})"


def price(sym):
    out = stockanalysis_price(sym)
    if out.startswith(f"{sym}=") and "ERR" in out:
        time.sleep(2)
        out = yahoo_price(sym)
    return out


def news_headlines(n=5):
    """Google News RSS (keyless) — real headlines, not homepage junk."""
    q = urllib.parse.quote("inverter ban OR Enphase OR SolarEdge FCC")
    try:
        raw = http_get(f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en")
    except Exception:
        return ["(news-unavailable)"]
    out = []
    for m in re.finditer(r"<item>(.*?)</item>", raw, re.S):
        it = m.group(1)
        t = re.search(r"<title>(.*?)</title>", it, re.S)
        s = re.search(r"<source[^>]*>(.*?)</source>", it, re.S)
        if t:
            title = re.sub(r"<!\[CDATA\[|\]\]>", "", t.group(1)).strip()
            src = s.group(1).strip() if s else "news"
            out.append(f"{title}@{src}")
            if len(out) >= n:
                break
    return out or ["(no-results)"]


def load():
    try:
        return json.load(open(STATE))
    except Exception:
        return {}


def main():
    os.makedirs(DATA, exist_ok=True)
    prices = [price("ENPH")]
    time.sleep(2)
    prices.append(price("SEDG"))
    news = news_headlines(5)
    latest = {"prices": prices, "news": news}
    prev = load().get("latest")
    json.dump({"prev": prev, "latest": latest}, open(STATE, "w"), indent=1)
    print("ENPH/SEDG: " + " | ".join(prices) + "  ||  FCC news: " + " | ".join(news))


if __name__ == "__main__":
    main()
