---
name: "manage-google-calendar-events"
description: "Create, update, or delete Google Calendar events via tools/gc/gcal.py from appointment letters, business cards, or voice notes."
---

# Manage Google Calendar events

All calendar event work goes through `/Users/openclaw/.openclaw/workspace/tools/gc/gcal.py` (absolute path — the default cwd is not the workspace, so a relative `tools/gc/` cd fails). Times are America/New_York.

**Interpreter (always):** run gcal.py with `/Users/openclaw/.hermes/hermes-agent/venv/bin/python3.11 gcal.py …` — plain `python3` resolves to an interpreter missing `requests`/`google.auth`, and the script's error message then misleadingly claims "google-auth / google-api-python-client not installed" even when the deps exist elsewhere. Don't hunt for interpreters one by one; use the hermes venv path directly. Confirm health with `gcal.py test` (prints `OK — primary calendar: …`).

## Create
0. **List first for travel events (flights, hotels, trips).** Before creating from a pasted booking card or email, run `python3 gcal.py list "<trip start>" "<trip end>"`. Google auto-imports flight and hotel events from booking emails — including confirmations forwarded into the assistant mailbox — so the legs are often already on the calendar. If they are: do NOT create the events; instead `update` the existing ones' `--desc` with the booking number, PNRs, ticket numbers, per-airport local times, and visa/transit notes. If you already created duplicates before noticing, delete yours (`delete <id>` per event) and keep the auto-imported originals — EXCEPT auto-imported events are type `fromGmail`: the API returns 400 `eventTypeRestriction` if you try to ADD attendees to them (description-only updates work). If your gcal.py-created duplicate is the one carrying the invitees (Asif/Daiane) and the fromGmail twin has none, reverse the rule: enrich your event's desc, keep it, and delete the fromGmail twin.
1. Run `python3 gcal.py create "<title>" "<YYYY-MM-DD HH:MM>" "<YYYY-MM-DD HH:MM>" --loc "<location>" --desc "<details>"`.
   - Done when output shows `created: <htmlLink>` and `id: <event-id>`.
2. Save the printed event id — it is required for later update/delete.
3. Reply with a one-line summary per event plus its htmlLink; note that default invitees (Asif, Daiane) were added automatically.

## Copy an existing event (next-year / "same as today" requests)
1. `list` the source event's window to get its id and start time, then read the FULL event (location, description, end time, attendees) via raw Calendar REST — gcal.py has no `show` command and `list` prints only start/title/id/attendees, so don't burn attempts on `--desc`/`--verbose`. Before the REST call, run any gcal.py command (`test` is enough) to force a token refresh, then read the token under key `token` in `~/.openclaw/secrets/gcal-token.json` and GET `…/calendars/primary/events/<id>`.
2. Copy title, location, and description verbatim; keep attendees (create adds Asif + Daiane by default).
3. Compute the new end as new-start + the ORIGINAL event's duration (end − start from the REST fetch) — don't assume a round hour.
4. Use the user's stated new time exactly (e.g. "next year Dec 13 10am" means 10:00, even if the source event was 10:15). If a provider confirmation later shows a different time, flag the discrepancy and offer to shift — the provider's text is authoritative for their booking, not for your calendar guess.

## Update
1. Run `python3 gcal.py update <event-id>` with only the fields that change: `--title`, `--desc`, `--loc`, `--start`, `--end`, `--att <email>`, `--remove-att <email>`, `--notify all|none`.
   - Done when output shows `updated: <htmlLink>` and the current attendee list.
2. Update is merge-style: unpassed fields keep their values and existing attendees are never dropped.
3. When changing a time, pass `--start` and `--end` together; the Calendar API requires both on a patch.
4. Check the printed attendee list still contains the expected guests.

## Delete
1. Run `python3 gcal.py delete <event-id>`.
   - Done when output shows `deleted <event-id>`.
2. Confirm the deletion; if the user had multiple related events, list what remains.

## Verify details before finalizing
1. If a location or phone number is ambiguous (e.g., a campus code like "Madison_300 Madison"), web-search the provider's official site and use the verified address, floor, and phone.
   - Done when the event location matches the provider's published address.
2. Put the verified address and phone in the event description, noting the source.
3. Save new provider contacts from business cards to the Healthcare contacts section of USER.md.

## OAuth token lifecycle (learned 2026-09-15, the 'why it died' fix)
- The OAuth consent screen for client `730880345642-…` (project `openclaw-assistant`) was PUBLISHED (In production) — refresh tokens no longer hit the 7-day Testing-mode expiry (that expiry was the real cause of the Sep-12 silent death: token issued Sep 5 in Testing mode, died day 7, first reuse exposed it 10 days later).
- Re-auth procedure when the refresh token is revoked (`invalid_grant`): `gcal.py auth-link` prints a one-tap PKCE consent URL; user taps it, says Continue, pastes back the `http://localhost/?state=…&code=…` line; exchange the code + the verifier from `~/.openclaw/secrets/gcal-pkce.json` at the client's token_uri (client_secret from client.json's `installed` block) and write the new token to `gcal-token.json`. BEFORE exchanging, verify the pasted URL's state matches the pkce file's state (a scheduler can overwrite the pkce file between mint and tap → `Missing code verifier` / `Bad Request`).
- A daily `gcal-token-keeper` cron (09:00, --no-agent) runs `gcal.py test` and is silent when healthy; on failure it mints (or reuses a <12h-fresh pending) one-tap link and delivers it to the user's chat. It judges health on the `OK` marker in stdout, never on exit code (gcal.py `test` had a missing-return exit-1 bug, since fixed).
- Guest-edit limits: on events Asif (arahmed@gmail.com) organizes, the assistant mailbox (asifopenclaw24) is a guest — it can update description/attendees/RSPV but the LOCATION field returns 400 even for identical re-writes. Put address detail in the description instead.
- **Direct API calls 401 on a stale access token mid-session.** The token file holds a short-lived access token, and every gcal.py invocation silently refreshes and rewrites the file — so gcal.py keeps working while a raw curl reusing the older token dies (401 can appear minutes after a perfectly successful gcal.py run). Before any raw Calendar REST call, run any gcal.py command (even `test`) to force a refresh, THEN re-read the file. A 401 on a direct call is a stale token, not a revocation: treat it as `invalid_grant` only if the refresh itself fails.

## Flight events
- One event per segment, America/New_York (home timezone); the description carries each end's LOCAL time ("dep JFK T1 8:15 PM EST → arr IST 2:10 PM"), aircraft, baggage rules, visa/transit requirements, and a warning for any tight connection (e.g. <2h international).
- If the user pastes only the "Arrive" card: identify the route with the local SearXNG search (`https://searx.tranquillo.casa/search?q=<flight number>+flight+schedule&format=json` — results include route + aircraft, which also cross-checks the pasted aircraft type). Back-compute departure = arrival − duration ONLY when both airports share the same timezone; always tell the user the departure is inferred and offer to correct it from the departure card.

## Notes
- **Auto-imported (email-generated) events:** update them with gcal.py — that works. A raw REST PUT to the Calendar API with only `description` returns 400 on these; don't retry the raw path. If you must call the API directly, the access token lives under the key `token` in `~/.openclaw/secrets/gcal-token.json` (NOT `access_token`).
- A printed office reminder card/letter naming a date + doctor + time is a notice of an **already-booked** appointment (offices mail these ahead of visits) — the task is transcribing it to the calendar, not (re-)booking; say so in the reply so the user doesn't call the office. Only treat it as a new booking request if the card is a fill-in request form.
- When the user asks to "set an appointment" and then says they already have one booked: don't just decline — run `gcal.py list` over the appointment's date window first. The assistant mailbox often has no record of appointments booked directly through the office, so an empty window means the reminder event is still worth creating (say it's a reminder, not the booking). If the date lands on a holiday or holiday-eve (e.g. Dec 24/25, Dec 31/Jan 1), flag that offices close early or cancel — suggest calling to confirm, and put the office phone in the event description.
- When the user corrects a date/time mid-request ("sorry, Dec 28"), re-run the duplicate check for the NEW window before creating — don't assume the old check still applies.
- The script prints Python EOL/OpenSSL warnings to stderr; append `2>&1 | grep -v "Warning\|warnings.warn"` when clean output matters.
