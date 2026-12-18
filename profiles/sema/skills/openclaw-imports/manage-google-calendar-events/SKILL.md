---
name: "manage-google-calendar-events"
description: "Create, update, or delete Google Calendar events via tools/gc/gcal.py from appointment letters, business cards, or voice notes."
---

# Manage Google Calendar events

All calendar event work goes through `tools/gc/gcal.py` (run from `tools/gc/`). Times are America/New_York.

## Create
1. Run `python3 gcal.py create "<title>" "<YYYY-MM-DD HH:MM>" "<YYYY-MM-DD HH:MM>" --loc "<location>" --desc "<details>"`.
   - Done when output shows `created: <htmlLink>` and `id: <event-id>`.
2. Save the printed event id — it is required for later update/delete.
3. Reply with a one-line summary per event plus its htmlLink; note that default invitees (Asif, Daiane) were added automatically.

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

## Notes
- The script prints Python EOL/OpenSSL warnings to stderr; append `2>&1 | grep -v "Warning\|warnings.warn"` when clean output matters.
