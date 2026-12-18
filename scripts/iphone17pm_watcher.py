#!/usr/bin/env python3
"""iPhone 17 Pro Max deal watcher.

Runs on a schedule; a cron MONITOR wraps it — exact-bytes hash of the digest
line suppresses the run when nothing meaningful changed, and fires the agent
only when the (banded) deal-state actually shifts.

Sources (all verified curl-reachable + parseable from this host):
  1. Slickdeals RSS  — community 17 Pro Max deals (the real "deal" firehose)
  2. Amazon          — new + Renewed 17 Pro Max, tracked in price BANDS
  3. Apple Certified Refurb — pings the moment a 17 Pro Max refurb is listed

The digest is intentionally CATEGORICAL (not exact prices) so a $5 price wobble
on Amazon does not fire; a new Slickdeals deal, a price crossing a $25 band, or
a 17 Pro Max appearing in Apple refurb does. Transient source outages are
absorbed (they read as "no change"), never fatal. Always exits 0.

Self-healing: a deal token that repeats for REPEAT_LIMIT runs is treated as
stale and cleared, so a dead deal cannot keep the job "firing" forever.

New 256GB 17 Pro Max list reference = $1199.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.4 Safari/605.1.15")
NEW_LIST_256 = 1199.0
# Meaningful-deal thresholds (256GB reference). Renewed under ~85% of list is a
# real deal; new under list by more than ~8% is a carrier/cashback-level deal.
RENEWED_DEAL_FRAC = 0.85
NEW_DEAL_FRAC = 0.92

ACCESSORY_MARKERS = ("Case", "Cover", "Skin", "Screen", "Protect", "Charger",
                     "Cable", "Film", "Stand", "Holder", "Defender", "Series",
                     "Glass", "Lens", "Grip", "Wall", "Car", "Kit", "Adapter")


def curl(url, timeout=28, headers=None):
    h = ["-A", UA, "-m", str(timeout), "-sL", "--compressed",
         "-w", "\n__CODE__:%{http_code}"]
    for k, v in (headers or {}).items():
        h += ["-H", "%s: %s" % (k, v)]
    try:
        r = subprocess.run(["curl"] + h + [url],
                           capture_output=True, text=True, timeout=timeout + 15)
        o = r.stdout
        m = re.search(r"__CODE__:(\d+)\s*$", o)
        code = int(m.group(1)) if m else 0
        if m:
            o = o[:m.start()].strip()
        return code, o
    except Exception as e:
        return 0, "ERR %s" % e


def is_17pm(title):
    t = title.lower()
    return "pro max" in t and ("17" in t)


def slickdeals_deals():
    """17 Pro Max community deals: list of {title, link, price}."""
    deals, seen = [], set()
    for q in ("iphone+17+pro+max", "iphone+pro+max"):
        url = ("https://slickdeals.net/newsearch.php?searchin=deals&search="
               + q + "&mode=search&forums=0&quick=1&rss=1")
        code, body = curl(url, timeout=25)
        if code != 200 or not body:
            continue
        try:
            root = ET.fromstring(body)
        except Exception:
            continue
        for item in root.iter("item"):
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            if not title or link in seen or not is_17pm(title):
                continue
            seen.add(link)
            pm = re.search(r"\$\s?([\d,]+\.?\d*)", title)
            deals.append({"title": title, "link": link,
                          "price": float(pm.group(1).replace(",", "")) if pm else None})
    return deals


AMZ_WALL_MARKERS = ("bm-verify", "robot check", "captcha",
                    "to discuss automated access")


def _amz_wall_fallback(url):
    """Headless-Chromium fallback for Amazon's soft-wall (200 + JS redirect
    stub). The headless shell executes the bot-check JS and returns the real
    page. Returns the HTML body, or '' on any failure (caller then treats
    the source as unavailable — same as a wall, so the digest stays stable)."""
    helper = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "amz_headless_wait.py")
    try:
        r = subprocess.run([sys.executable, helper, url],
                           capture_output=True, text=True, timeout=150)
        return r.stdout or ""
    except Exception:
        return ""


def amazon_prices():
    """Cheapest new + renewed 17 Pro Max phone on Amazon (accessories excluded)."""
    url = "https://www.amazon.com/s?k=iphone+17+pro+max"
    code, body = curl(url, timeout=28, headers={"Accept-Language": "en-US,en;q=0.9"})
    # Soft-wall detection: the stub is tiny and/or carries bot-check markers.
    # A genuine (empty) results page is still large with page chrome.
    head = (body or "")[:4000].lower()
    walled = (code != 200 or not body
              or any(m in head for m in AMZ_WALL_MARKERS)
              or ('data-asin' not in body and len(body) < 100000))
    if walled:
        body = _amz_wall_fallback(url)
    if not body or 'data-asin' not in body:
        return None
    blocks = re.split(r'<div[^>]*data-asin="([A-Z0-9]{10})"', body)
    new_min, ren_min, samples = None, None, []
    for i in range(1, len(blocks) - 1, 2):
        blk = blocks[i + 1]
        mt = re.search(r'aria-label="([^"]*iPhone 17 Pro Max[^"]*)"', blk)
        if not mt:
            continue
        title = mt.group(1)
        if not any(s in title for s in ("256GB", "512GB", "1TB", "US Version")):
            continue
        if any(x in title for x in ACCESSORY_MARKERS):
            continue
        # Watch contract: CARRIER-UNLOCKED only. Amazon's grid mixes locked
        # carrier variants (e.g. "for AT&T (Renewed)") which are much cheaper
        # but useless to this buyer — filtering them here keeps the digest
        # token tied to the unlocked deal region. (2026-12-14: a $925.72
        # AT&T-locked renewed unit false-flagged the R:37 band.)
        if "Unlocked" not in title:
            continue
        is_renewed = "Renewed" in title
        pm = re.search(r'a-price[^>]*>\s*<span class="a-offscreen">\$([\d,]+\.?\d*)', blk)
        if not pm:
            continue
        price = float(pm.group(1).replace(",", ""))
        if is_renewed:
            if ren_min is None or price < ren_min:
                ren_min, samples = price, samples + ["R %s" % title[:55]]
        else:
            if new_min is None or price < new_min:
                new_min, samples = price, samples + ["N %s" % title[:55]]
    return {"new_min": new_min, "renewed_min": ren_min, "samples": samples[:4]}


def apple_refurb_has_17pm():
    """Presence of a 17 Pro Max in Apple's refurb feed (boolean, + name)."""
    code, body = curl("https://www.apple.com/shop/refurbished/iphone", timeout=28)
    if code != 200 or not body:
        return False, None
    i = body.find("window.ECHO_CONFIG = {")
    hay = body[i:] if i >= 0 else body
    m = re.search(r'17\s+Pro\s+Max[^"]{0,40}(256GB|512GB|1TB)', hay)
    return bool(m), ("iPhone 17 Pro Max %s" % m.group(1) if m else None)


def band(x):
    return None if x is None else int(x // 25)


def money(x):
    if x is None:
        return "?"
    return "${:,.0f}".format(x) if x == int(x) else "${:,.2f}".format(x)


def amz_deal_token(amz):
    """Stability-proof Amazon contribution.

    Amazon intermittently soft-walls this host (200 + a tiny stub), so we must
    NOT hash raw prices — a working-then-walled flip would change the digest
    and false-fire. Instead: 'none' unless a 17 Pro Max is actually in the
    deal region (renewed < 85% of list, or new < 92% of list). Only a genuine
    deal crossing that line emits a stable token. Unavailable == above-threshold
    == 'none', so availability flaps are silent.
    """
    if not amz:
        return "none"
    tokens = []
    if amz["renewed_min"] is not None and amz["renewed_min"] < NEW_LIST_256 * RENEWED_DEAL_FRAC:
        tokens.append("R:%d" % band(amz["renewed_min"]))
    if amz["new_min"] is not None and amz["new_min"] < NEW_LIST_256 * NEW_DEAL_FRAC:
        tokens.append("N:%d" % band(amz["new_min"]))
    return "|".join(sorted(tokens)) if tokens else "none"


def sd_deal_tokens(sd):
    """Set of real (below-list) 17 Pro Max Slickdeals — a new posting fires."""
    toks = []
    for d in sd:
        if d["price"] is not None and d["price"] < NEW_LIST_256:
            toks.append("%s|%d" % (d["link"], band(d["price"])))
    return sorted(set(toks))[:10]


STATE_FILE = os.path.expanduser("~/.hermes/state/iphone17pm_amz.json")
AMZ_TOKEN_TTL = 20 * 3600  # 20h: reuse last good Amazon token while walled
# A deal token that repeats this many consecutive runs is stale (the deal died
# or was a false positive) and gets cleared so the job can re-fire on the next
# genuine transition. Without this the digest never changes again and the
# monitor suppresses every run forever.
REPEAT_LIMIT = 3


def load_amz_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_amz_state(tok, repeat=1):
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        with open(STATE_FILE, "w") as f:
            json.dump({"token": tok, "ts": time.time(), "repeat": repeat}, f)
    except Exception:
        pass


def main():
    sd = slickdeals_deals()
    amz = amazon_prices()
    app_present, app_name = apple_refurb_has_17pm()

    sd_toks = sd_deal_tokens(sd)

    # ---- Amazon token + self-healing state ----
    st = load_amz_state()
    prev_tok = st.get("token")
    if amz is None:
        # Amazon walled/unavailable: fetch failed => UNKNOWN, not "no-deal".
        # Reuse the last good token so a wall flap cannot change the digest
        # (false fire) — see product-price-monitor: never overwrite last good
        # observation with an error state. Falls back to "none" once stale.
        if time.time() - float(st.get("ts") or 0) < AMZ_TOKEN_TTL:
            amz_tok = prev_tok or "none"
        else:
            amz_tok = "none"
    else:
        amz_tok = amz_deal_token(amz)
    # Count consecutive runs carrying the same non-'none' deal token.
    if amz_tok != "none" and amz_tok == prev_tok:
        repeat = int(st.get("repeat") or 1) + 1
    else:
        repeat = 1
    # Stale-out: clear the state so a dead deal stops re-firing the job.
    staled_out = amz_tok != "none" and repeat >= REPEAT_LIMIT
    if staled_out:
        amz_tok = "none"
    save_amz_state(amz_tok, repeat=0 if staled_out else repeat)

    apple_tok = bool(app_present)

    # ---- CATEGORICAL, STABILITY-PROOF digest ----
    # Pure function of the three tokens only. A source flapping between
    # "walled" and "working-but-no-deal" emits the SAME tokens (none), so the
    # digest — and, below, the printed output — is byte-stable. It fires ONLY
    # when a genuine deal crosses a threshold or a new deal is posted.
    digest_src = json.dumps(
        {"sd": sd_toks, "amz": amz_tok, "apple": apple_tok}, sort_keys=True)
    digest = hashlib.sha256(digest_src.encode("utf-8")).hexdigest()[:16]

    # ---- Verdicts: ONLY when the relevant token says a deal exists ----
    verdicts = []

    # Slickdeals deals (only below-list ones are in sd_toks). Print the BAND
    # + stable link only — NOT the title — so the printed output is a pure
    # function of the band (what the monitor hashes). A within-band price or
    # title drift must not re-fire; a genuinely new link/band does. The agent,
    # at fire time, fetches and reports the exact deal.
    for t in sd_toks:
        link, b = t.split("|", 1)
        b = int(b)
        lo, hi = b * 25, (b + 1) * 25 - 1
        verdicts.append("Slickdeals 17 Pro Max deal in the %s–%s band" %
                        ("${:,}".format(lo), "${:,}".format(hi)))
    # Amazon deals (only when a token exists)
    for t in amz_tok.split("|"):
        if t == "none":
            continue
        kind, b = t.split(":", 1)
        b = int(b)
        lo, hi = b * 25, (b + 1) * 25 - 1
        if kind == "R":
            verdicts.append("Amazon Renewed 17 Pro Max in the %s–%s band (renewed deal)" %
                            ("${:,}".format(lo), "${:,}".format(hi)))
        else:
            verdicts.append("Amazon NEW 17 Pro Max in the %s–%s band (below list)" %
                            ("${:,}".format(lo), "${:,}".format(hi)))
    if apple_tok:
        verdicts.append("Apple Certified Refurb 17 Pro Max is NOW LISTED%s" %
                        (" (%s)" % app_name if app_name else ""))

    # ---- Emit: a function of the TOKENS only (not raw prices) ----
    # This is what the cron monitor hashes; it is byte-stable across
    # walled/working-no-deal states.
    amz_state = amz_tok if amz_tok != "none" else "no-deal"
    apple_state = "LISTED" if apple_tok else "not listed"
    print("iPhone 17 Pro Max watch  (digest %s)" % digest)
    print("  slickdeals: %d deal(s) below list | amazon: %s | apple refurb: %s"
          % (len(sd_toks), amz_state, apple_state))
    if verdicts:
        print("  POSSIBLE DEALS:")
        for v in verdicts[:12]:
            print("    * " + v)


if __name__ == "__main__":
    main()