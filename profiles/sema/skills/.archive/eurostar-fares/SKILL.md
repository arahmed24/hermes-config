---
name: eurostar-fares
description: "Price/book Eurostar trains; find sales. Direct gateway API."
---

# Eurostar fares & deals

Do NOT scrape Eurostar HTML: the site is JS-rendered and guessed URL paths return 404. All fare, deal, and timetable data is exposed through the same public GraphQL gateway the site itself calls — call it directly with plain HTTP.

## Per-date cheapest fares (the main task)
1. Endpoint: `POST https://site-api.eurostar.com/gateway` (GraphQL). Required headers: `Content-Type: application/json`, `Origin: https://www.eurostar.com`, `Referer: https://www.eurostar.com/`, desktop Chrome User-Agent. Missing Origin/Referer gets you blocked.
2. UIC station codes: **London St Pancras Int'l = 7015400, Paris Gare du Nord = 8727100**. Other stations: query `popularStations` (variables `{market: "UK", language: "EN", popularStationCombined: true}`) or capture from the page.
3. Operation `cheapestFaresSearch`, variables shape:
   ```json
   {"currency":"GBP",
    "productFamiliesSearch":["PUB_STANDARD","RED_PUB_STANDARD"],
    "fares":[{"origin":"7015400","destination":"8727100","direction":"OUTBOUND","journeyType":"RETURN","startDate":"YYYY-MM-DD","endDate":"YYYY-MM-DD"},
             {"origin":"8727100","destination":"7015400","direction":"INBOUND","journeyType":"RETURN","startDate":"...","endDate":"..."}],
    "numberOfPassenger":1}
   ```
   Response: `data.cheapestFaresSearch[i].cheapestFares[]` = `{date, price}` per day, each direction. Windows up to ~2 months work fine. Report as a date table; these are per-date *minimums* (a specific train at checkout can cost a few £ more — say so).
4. **Missing the full query text?** Load a London→Paris page headlessly — the route page `https://www.eurostar.com/uk-en/train/london-to-paris` works (generic `/book/...` paths 404); (Playwright, system Chrome — `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` — bundled playwright browsers can be version-mismatched), capture the POST bodies sent to `site-api.eurostar.com/gateway`, and replay the captured operation with your own variable values. Variables are stable; only the query text needs capturing.
5. Train times for one day: operation `timetableServices`, variables `{date, originUic, destinationUic}` → per-train schedule/status.

## Deals & sales
- List live deal pages: `https://www.eurostar.com/uk-en/sitemap/deals.xml`. Main ones: `/uk-en/deals/eurostar-sale` (seasonal fare sale) and `/uk-en/deals/christmas-winter-tickets-sale` (peak/flexible tickets). Deal pages are server-side rendered — plain `curl` works for reading terms, dates, and prices.
- **Sales are short-lived** — check the "ends" date in the page text before promising a fare; a sale can close within hours.
- The cheapest fare tier (e.g. £35) is often gated to the Eurostar app / Club Eurostar login; the public floor fare is slightly higher (e.g. £39). Quote the public price, mention the app-only tier.

## Pitfalls
- The UK locale is **`uk-en`** — `en-gb` and `gb-en` both 404. All pages: `https://www.eurostar.com/uk-en/...`. When a Eurostar URL 404s, check the sitemap index first.
- The interactive booking flow sits behind an AWS WAF captcha + cookie wall; do not try to drive it headlessly. The gateway API above is the reliable path.
- Cheapest fares only rise as the travel date approaches — waiting rarely saves money on peak dates; midweek dates are the value sweet spot, weekend Fri/Sat legs are peak.
