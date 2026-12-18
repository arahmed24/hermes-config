---
name: farewatch-airfare-watching
description: Use when editing farewatch flight routes, dates, or alerts.
category: openclaw-imports
---

# Farewatch — airfare deal watching (Google Flights via fast-flights)

Tool: `/Users/openclaw/.openclaw/workspace/tools/farewatch`. Daily 09:00 ET cron announces deals to the Travel topic (353) of Personal AI and emails Asif+Daiane for scrape deals. The tool has its own SKILL.md in-tree (run/config reference); this skill is the WORKFLOW for changing what is watched and reading results.

## Golden rule
`config.json` is GENERATED — edit `routes-template.json` + `make-config.py`, then run `./venv/bin/python make-config.py`. Never hand-edit config.json; the next generation clobbers it.

## Removing a destination (trip booked / no longer interested)
Patch ALL FOUR places, then regenerate:
1. `routes-template.json` — delete the route entries (EWR + JFK; the generator derives the `-L` long-trip variants automatically).
2. `make-config.py` — the `FAR` set: controls which destinations get a `-L` (offset-7) variant. Remove the code AND leave a short comment why, so a future regeneration does not silently resurrect it.
3. `scan_dates.py` — the one-off scanner has its own `SHORT` / `LONG` / `FROMS_*` lists; it does NOT read config.json. Remove the code there too or one-off scans keep querying it.
4. The daily cron job `farewatch` prompt in `~/.hermes/cron/jobs.json` — its deal-site fallback has a HARD-CODED destination list. Edit the prompt (patch on jobs.json) to drop the destination and explicitly note it is no longer watched (e.g. tickets purchased), otherwise the fallback resurfaces those fares. Verify by re-reading the prompt after the write.

Then run `./venv/bin/python make-config.py` and print the resulting route names to confirm the set. If a one-off scan is running in the background when the route set changes: kill it (process_manage) and restart — its `data/scan_dates.json` is incremental and stale keys for dropped routes linger in the summary.

## Adding a date window (e.g. holiday weeks)
`make-config.py`'s built-in `holiday_departs()` only derives Fri-to-Mon departures from Mon/Tue *observed* holidays — Thanksgiving (Thu) and Christmas/New Year's (Fri) are MISSED by that rule. For explicit date windows:
1. Add the dates to the `HOLIDAY_WEEK_DEPARTS` table in make-config.py (date, label, anchor flag). Anchors (the actual holiday days) go to `priority_dates` = checked EVERY run; the surrounding week's dates ride the normal/long rotation lists.
2. Regenerate config; confirm the generator's stdout lists the new priority dates.
3. If the user wants PRICES NOW (not just future watching), run the one-off scanner in BACKGROUND with notify: `./venv/bin/python scan_dates.py YYYY-MM-DD [...]` (takes minutes, ~1 query/sec per destination). It is incremental and resumable — re-running with more dates is cheap.
4. If the daily cron's deal-site fallback should know about the window, note the anchor dates in its prompt (it cannot derive them itself).

## Reading results / alert hygiene
- `price: $0` (or `stops: Unknown`) = unpriced scraping artifact, NOT a deal. Drop it from reports; when it recurs for the same route, say so in one line.
- Deal reasons (check.py): at/below `target_price`; Google price level == low; below 85% of that (route,date) median; new all-time low for the (route,date). Dedupe: one alert per (reason, route, date) unless the price drops again or 48h pass (`data/alerts.json`).
- Exit code 2 = every route failed (network/Google, not a real signal) — the cron's failure line handles it; do not hand-investigate one transient failure.
- Round-trip price = cheapest outbound + cheapest return, each leg priced independently — that is Google's own best-flights semantics, not a mistake.

## Pitfalls
- SKD is mislabeled in `routes-template.json` (was "Uzbekistan (Samarkand)" — fixed 2026-10-16 to "Pakistan (Skardu)"): the IATA code SKD = Skardu, Pakistan (Samarkand is SAS). The scrapes and alerts price real Skardu flights; always label SKD as Skardu (Pakistan) in messages — yesterday's "Skardu" convention was right.
- 2026-09-10 onward: some routes fail per-query with `401 "no token provided"` (Google turnstile validation) while others succeed — partial failures, exit 0, still valid deals. Distinct from exit-2 total failure; only escalate if it persists for a whole day or most queries fail.
- The `-L` (offset-7) variants only exist for `FAR` destinations, and the EWR/JFK coverage is not symmetric — check the generated route list rather than assuming symmetry.
- scan_dates.py long haul is EWR-only by design; do not add JFK there without asking — it doubles scrape load against Google.
- Do not re-add a removed destination because a regenerated config looks incomplete — the FAR-set comment records why it left.
