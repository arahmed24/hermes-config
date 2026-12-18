---
name: travel-research
description: "Use when planning a trip: dates, prices, itineraries."
version: 1.0.0
---

# Travel Research

Trip planning: derive exact date ranges from the user's tickets, price lodging options, build a per-night itinerary, and present terse recommendations with working links.

## Procedure

1. **Date math first (most common failure).** Check-in day = the day the flight actually LANDS, not the day it departs — transpacific westbound flights cross the date line and arrive the next calendar day. Check-out = the day of the outbound departure. If the user's own booking link has different dates, point out the mismatch explicitly. Then count the hotel nights and split across cities so travel days don't collide with sightseeing (e.g. fly out of Tokyo at 5:45 PM → the last city's final night is only a transit morning: plan a ~10 AM shinkansen back and airport by ~3:30 PM).
2. **Price the lodging.**
   - **Airbnb: live prices work via a plain curl GET of the search URL** — full procedure in `references/airbnb-live-prices.md`. Search URL pattern: `https://www.airbnb.com/s/<AREA>/homes?checkin=YYYY-MM-DD&checkout=YYYY-MM-DD&adults=N` (add `&bedroom_minimum=1&bedroom_maximum=1` for 1-bedroom, `&price_max=<USD>` to cap).
   - **Booking.com blocks automated price pulls** (JS-loaded, bot-walled). Fall back to SearXNG for cached OTA price mentions (Expedia/Klook snippets say "As of <date>… start from $X"). Always label these as stale snapshots with their date, never as live.
   - **Marriott Friends & Family (Explore Rate, code MMP):** bookable ONLY through a Marriott employee who makes the reservation for the user; there is no self-service code entry. Japan is a restricted market — the rate is not always available at all properties, so verify availability before recommending it over a cheaper non-Marriott.
3. **Shopping (Japan trips — watches/luxury):** research the secondhand market remotely and hand the user phone-side searches. Channel map (what works from the home machine vs in-country only), gold-grading rules, and price benchmarks: `references/japan-secondhand-shopping.md`.
4. **Present per the output rules below.**

## Output rules (user preference)

- One consolidated reply, bullets, bold for prices/links. Exactly **one explicit "my pick" with the reasoning** (price + rating + safety feature like free cancellation), then 3–5 alternatives.
- **Links must be real, direct, working URLs.** For Airbnb that means the public room number (`airbnb.com/rooms/<listingId>`). Airbnb's internal `propertyId` (19 digits, starts 1715…) looks similar but does NOT open as a listing — never emit it as a link (see references for how to get the real ID).
- When a live price is impossible, say so in one line and give the best sourced number with its as-of date.
- End with one concrete next step (usually: the next city's prices, or a booking action).

## Pitfalls

- Never build a hotel date range from the departure date of a westbound transpacific flight — the landing date is +1 day.
- Never present an OTA snapshot price (Booking/Expedia via search) as live; the price for the user's exact dates requires the Airbnb method or the user opening the page.
- Don't over-split: a 2-night Kyoto + 1-night Osaka is the standard compact Tokyo–Kansai shape; a 1-night Kyoto is doable (Fushimi Inari sunrise + Kinkaku-ji fit) but rushed — offer both and say which you'd pick.
- Shinkansen: individual tickets beat the JR Pass for 2–3 long-haul legs (pass is 50,000¥); booking opens 2 months out, so if the trip is <2 months away it is already open — say so and name the SmartEX app.
