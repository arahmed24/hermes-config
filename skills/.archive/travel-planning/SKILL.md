---
name: travel-planning
description: "Use when planning a trip: dates, hotels, trains, day-by-day."
---

# Travel Planning

Multi-day trip planning for Asif (travels with Daiane). Active trip states: `references/japan-trip-2026.md` (Japan, done) and `references/san-juan-trip-2026.md` (San Juan PR, Oct 28–Nov 2) — read the matching one first when a trip question arrives.

## Standing rules
- **Hotel check-in = actual arrival day.** US→Japan flights land the day AFTER departure (date line). OTA booking URLs often encode the departure date or are off by one — verify against the flight's arrival time and flag the mismatch before the user books.
- **Compute lead time from `date`, never from memory.** A 2-months-ahead booking window: a flight 2 weeks out is already inside the window and bookable now. State the exact window instead of estimating.
- **Live hotel prices: Google Hotels via headless Chromium works for the exact dates** (verified Oct 6 2026). URL: `https://www.google.com/travel/search?q=hotels+in+<CITY>&checkin=YYYY-MM-DD&checkout=YYYY-MM-DD&curr=USD&hl=en&gl=us` — ISO dates work; `YYYYMMDD` is silently ignored (page then warns "Prices shown for <default weekend>"). Render per headless-chromium-render skill; list view shows per-night "from" prices plus DEAL / "GREAT DEAL" tags with "% less than usual". These are live, not OTA snapshots. Caveat: per-night minimum-room rates; taxes and final room tier appear at booking time.
- **Booking.com returns 0 bytes to plain HTTP; don't retry scraping it.** For a named hotel without a Google Hotels listing, benchmark via local SearXNG: `https://searx.tranquillo.casa/search?q=<hotel name>+<city>+price+<year>&format=json` — Expedia/Agoda/Trip.com snippets carry "as of <date> ... $X" quotes. Cite the quote's date and tell the user to confirm on the live page.
- **Guessing hotel .com domains from this host is a trap:** DNS gaps + bot walls make most return 000/406 even when the site is fine. Probe candidate domains with curl before emitting any hotel URL; emit only verified links, or the Google Hotels deep link for the whole shortlist.

## Japan domain notes
- JR booking window opens 2 months ahead; book via the SmartEX app (English, phone QR ticket — no printing).
- JR Pass (¥50,000/7d since 2023) is only worth it when the total shinkansen spend exceeds it. Three long legs (~¥34,000 total) = buy individual tickets.
- Tokyo→Kyoto: Nozomi 2h 15m. Westbound, right side = Fuji view in clear weather; reserve seats for the long legs early.
- Haneda (United's US route) → city center ~20 min; plan airport drop-off 2.5–3h before an international departure.

## Workflow (new trip)
1. Establish flight facts (arrival day, airport, return time) → derive each night's city.
2. Split nights across cities; anchor bases near shinkansen/transit hubs.
3. Shortlist 2–3 hotels per city at a price tier; benchmark each via SearXNG.
4. Deliver day-by-day plan with times, transport legs, booking deadlines, and one concrete next action.