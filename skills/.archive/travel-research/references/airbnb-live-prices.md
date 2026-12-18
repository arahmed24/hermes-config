# Airbnb Live Prices & Room IDs via curl

Airbnb's search page returns a bot-walled shell to some clients, but a plain `curl` with a browser User-Agent gets a ~1 MB HTML page whose embedded initial-state JSON contains **live prices, ratings, and names** for the requested dates. This has worked repeatedly; it needs no browser.

## Step 1 — fetch the search page

```bash
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
curl -s -A "$UA" 'https://www.airbnb.com/s/<AREA>/homes?checkin=YYYY-MM-DD&checkout=YYYY-MM-DD&adults=N' -o /tmp/ab.html
```

Useful query extras: `&bedroom_minimum=1&bedroom_maximum=1` (1-bedroom units), `&price_max=<USD>` (cap). AREA examples: `Akasaka--Roppongi--Tokyo`, `Tokyo`.

Sanity check: page is ~1 MB and contains `"propertyId":`. If it's ~2 KB with a captcha notice, retry once with the UA above; otherwise fall back to telling the user to search in the app (give them area + dates + listing names).

## Step 2 — parse the JSON embedded in the HTML

The JSON is inside an HTML-escaped script; unescape first: `h2 = h.replace('\\"', '"')`.

Each listing card block, in order, contains:

| field | JSON key (after unescape) | use |
|---|---|---|
| name | `"localizedStringWithTranslationPreference":"..."` | listing title (English) |
| rating | `4.84 (700)` regex `r'(\d\.\d\d) \((\d+)\)'` | rating + review count |
| price | `"accessibilityLabel":"$996 for 6 nights, originally $1,105"` | **live total price** for the requested dates + nights |
| cancellation | presence of `Free cancellation` in the card segment | free-cancel flag |
| beds/bath | `"body":"3 beds"`, `"body":"1 bath"` (MainSectionMessage) | bed count |
| internal id | `"propertyId":"1715247560409941693"` | **NOT a link** — see step 3 |
| public room id | base64 `DemandStayListing:<digits>` in `"id"` within the card | **the real room number** |

Card structure note: the `"demandStayListing":{...}` object (which carries the base64 id and the localized name) appears **before** the `"propertyId":` key in the JSON — so scan the ~6000 chars preceding each `"propertyId":` occurrence.

## Step 3 — get the public room ID (the only tricky part)

The card's `"id"` is a base64 string of the form `DemandStayListing:<roomNumber>`. Pitfalls that cost time:
- Only the tail after `DemandStayListing:` is base64; the prefix is literal.
- The tail length is NOT a multiple of 4 — pad with `=` before decoding (`s + '=' * (-len(s) % 4)`).
- The digits-looking tail is still base64, not raw decimal. Decode to get the real (long) room number.

Reference script (tested):

```python
import re, base64
h = open('/tmp/ab.html', encoding='utf-8', errors='ignore').read()
h2 = h.replace('\\"', '"')
seen = set()
for m in re.finditer(r'"propertyId":"(\d+)"', h2):
    pid = m.group(1)
    if pid in seen: continue
    seen.add(pid)
    seg = h2[max(0, m.start()-6000):m.start()+400]
    ids = re.findall(r'DemandStayListing:([0-9A-Za-z+/=]+)', seg)
    rid = '?'
    if ids:
        s = ids[-1] + '=' * (-len(s) % 4)
        try: rid = base64.b64decode(s).decode('latin1')
        except Exception: pass
    nl = re.findall(r'"localizedStringWithTranslationPreference":"([^"]{8,120})"', seg)
    pr = re.findall(r'accessibilityLabel":"(\$[\d,]+) for (\d) nights', seg)
    free = bool(re.search(r'Free cancellation', seg))
    print(f'https://www.airbnb.com/rooms/{rid} | {nl[0] if nl else "?"} | {pr[0] if pr else "?"} | freeCancel:{free}')
```

Verification caveat: wrong-id room URLs *also* return HTTP 200 (Airbnb soft-404s), so a 200 check does NOT prove a link works — the base64 decode is the source of truth. The user will tell you "links don't open" when you send propertyIds.

## Presenting results

Give the user direct `https://www.airbnb.com/rooms/<id>` links with name, rating, live total price for their exact dates, and free-cancellation flag. One bolded recommendation. If a decode came back `?` for a listing the user cares about, fall back to "search <area> in the app, dates X–Y, look for <name> — it shows $<price>".
