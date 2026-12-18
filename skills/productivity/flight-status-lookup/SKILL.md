---
name: "flight-status-lookup"
description: "Use when asked a flight's arrival time, gate, or delay."
version: "1.0.0"
author: "Arthur"
license: "MIT"
metadata:
  hermes:
    tags: [travel, flights, status, json-api]
    related_skills: [farewatch-airfare-watching, blocked-page-recovery, local-weather]
---

# Flight Status Lookup

Given a flight number (optionally a date), report scheduled vs estimated arrival, terminal, gate, baggage belt, and time remaining.

## When to Use

- "What's the arrival time of UA1234?" / "is my flight delayed?" / "which gate does it land at?"
- Any request naming a flight number plus an airport, a pickup, or a terminal.
- Not for fare shopping or route watching — that is `farewatch-airfare-watching`.


## Procedure

1. **Get the current time first** — `date "+%Y-%m-%d %H:%M %Z"`. Every "minutes out" figure is relative to this; never compute it from the conversation's context date.
2. **Pull status from FlightStats** (undocumented but stable JSON endpoint):
   ```
   curl -s 'https://www.flightstats.com/v2/api-next/flight-tracker/UA/554/2026/12/7' \
     -H 'User-Agent: Mozilla/5.0' -H 'Referer: https://www.flightstats.com/'
   ```
   Shape: `<carrier>/<number>/<YYYY>/<M>/<D>` with **no zero-padding**. The `Referer` header matters.
3. **Read the arrival block**: `data.arrivalAirport` holds `name`, `terminal`, `gate`, `baggage`, and `times` with both `scheduled` and `estimatedActual`. Each time entry carries `time`, `ampm`, `time24`, and `timezone` — quote the local airport timezone, not the user's.
4. **Print before parsing by eye** — dump the nested dict rather than grepping, because field names drift between carriers:
   ```
   python3 -c "import json,sys; d=json.load(sys.stdin)['data']['arrivalAirport']; print(json.dumps(d, indent=1))"
   ```
5. **Report**: scheduled, estimated, delta, terminal/gate, baggage belt, and "~N minutes out" derived from step 1. Add a realistic walk-off-the-plane pad (~10–15 min after the estimated gate time).

## Pitfalls

- **Don't answer from a search-result snippet or a travel-agency page.** Those carry the *scheduled* timetable and go stale; the ask is almost always about the live estimate.
- **Airline icon/marketing codes ≠ the API carrier code.** `UA` maps to `UAL` on FlightAware but `UA` works on FlightStats — if one carrier-code form 404s, try the other before reporting no data.
- **This is one HTTP call. Do not spend five fetches.** FlightAware, FlightRadar24, Trip.com, and Airportia all serve challenge pages, JS shells, or 403s to plain curl; they are not worth retrying. FlightStats answers clean JSON on the first try.
- **If the flight already landed**, `estimatedActual` is the actual. Say "landed at X" rather than reporting a future estimate.
- **Confirm the route before presenting** — the same number can be reused across a carrier's schedule; state the origin/destination airports so a wrong-flight match is visible to the user.
