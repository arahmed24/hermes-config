---
name: asif-gmail
description: "Use for Asif mail lookups (IMAP, asifopenclaw24)."
---

# Asif's assistant mailbox (asifopenclaw24@gmail.com)

The dedicated assistant mailbox (NOT his personal arahmed@gmail.com — that one is not accessible from this machine). E-tickets/booking confirmations usually go to the personal account; the **Google Calendar invitation emails in this mailbox are the reliable source** for flights, appointments, and restaurant reservations.

## Contents to know
- Every Google Calendar event (flights, doctor visits, reservations) arrives here as an "Invitation:" email carrying times, locations, and confirmation numbers.
- A "Farewatch" cron posts daily fare-deal alerts (subject like "Flight deal: EWR-GIG ..."). These are *price alerts, not bookings* — never report a farewatch email as a booked flight.
- Booking confirmations **forwarded from the personal account** ("Fwd: Flight Booking Confirmed: ...") also arrive here — a third source alongside invitations and farewatch. These carry the real booking number, PNRs, and ticket numbers. Google auto-imports their flight/hotel legs into the calendar: before adding anything from such an email, list the calendar over the trip dates (manage-google-calendar-events covers the dedup).

## Access (current host: asifmacstudio, user `arahmed`)
Binary: `/Users/arahmed/.local/bin/himalaya` (v3.0.0). Config: `~/.config/himalaya/config.toml`, account `openclaw`. Password comes from `~/.hermes/bin/gmail-apppass.sh`, which reads `~/.hermes/secrets/gmail-apppass.txt`.

**Host move (Dec 17 2026).** The old `openclaw` user and `/Users/openclaw` no longer exist. Anything still pointing at `/Users/openclaw/tools/himalaya/himalaya`, `~/.openclaw/secrets/*`, or `~/.config/himalaya` under the old home is dead — use the paths above. Without `~/.hermes/secrets/gmail-apppass.txt` every mail call fails with "gmail app password missing"; the fix is a fresh Google app password dropped in that file (no config edit needed).

**himalaya v3 config schema (v1/v2 configs are rejected with "unknown field `backend`").** Use:
```toml
imap.server = "imap.gmail.com"
imap.sasl.plain.username = "..."
imap.sasl.plain.password.command = "/path/to/pw-script.sh"
smtp.server = "smtp://smtp.gmail.com:587"
smtp.starttls = true
mailbox.alias.inbox = "INBOX"
mailbox.alias.sent = "[Gmail]/Sent Mail"
```
Full reference on disk: `/Users/arahmed/.local/share/doc/himalaya/config.sample.toml`.
- List: `himalaya envelope list -m INBOX --page-size 50` (flag `*` = unread)
- Read: `himalaya message read <id>`
- `message read <id>` can fail with `FETCH returned no body` on some envelopes (large HTML/multipart); it is not fatal — fall back to the calendar invite content or skip.
- Read does NOT set \Seen. After processing unread mail, mark it: `himalaya flag add -m INBOX --flag seen <id...>` (flag values: seen/answered/flagged/draft), or watch jobs will reprocess the same envelopes forever.
- Watch-job dedupe: before reporting, grep `~/.hermes/cron/output/<jobId>/*.md` for the item's subject words; if a prior run already reported it, reply NO_REPLY. The FLAGS column in envelope list may show blank even for unseen mail — do not rely on it alone; compare against the last reported run's timestamp.

Fallback (stdlib IMAP, read-only; the `google-workspace` skill is unauthenticated):

```python
import imaplib, email
from email.header import decode_header, make_header
USER = "asifopenclaw24@gmail.com"
PASS = open("/Users/openclaw/.openclaw/secrets/gmail-apppass.txt").read().strip()
conn = imaplib.IMAP4_SSL("imap.gmail.com", 993)
conn.login(USER, PASS)
conn.select("INBOX", readonly=True)   # keep read-only; never set \Seen
typ, data = conn.search(None, '(OR (SUBJECT "flight") (SUBJECT "Invitation") SINCE 01-Sep-2026)')
for mid in data[0].split():
    typ, msgdata = conn.fetch(mid, "(RFC822)")
    msg = email.message_from_bytes(msgdata[0][1])
    print(msg.get("Date"), "|", str(make_header(decode_header(msg.get("Subject", "")))))
```

## Google Cloud notices in this mailbox
- A "free trial ended / upgrade to paid" Google Cloud notice is about a **GCP project on this Google account, not the Gmail inbox** — the free Gmail account itself is unaffected. Say that plainly before anything else.
- Before advising upgrade-or-ignore, find what actually depends on that project: (1) the OAuth client in `~/.openclaw/secrets/gcal-token.json` — its GCP **project number is the numeric prefix of `client_id`** (before the first `-`); (2) grep `.env`/secrets for `AIza` API keys and any `GOOGLE_CLOUD_PROJECT`-style settings; (3) **test the dependence live** — exchange the refresh token at `https://oauth2.googleapis.com/token` and make one read-only API call (e.g. Calendar `calendarList`). Working tokens + no API keys usually means only the OAuth client is at stake.
- Trial expiry mechanics (per Google's docs): trial resources enter a 30-day grace period, then are permanently deleted; upgrading attaches a billing account and can start charges beyond free-tier limits. Prefer recommending a **free-tier replacement project + fresh OAuth client** (durable, no billing) over a blind upgrade; if the user defers, offer a lightweight canary (periodic token-refresh check) while the grace window runs.

## Pitfalls
- **himalaya read ≠ seen:** `message read` prints the message but leaves \Seen unset; set it with `flag add --flag seen` after triage.
- **IMAP OR syntax:** `OR` is a parenthesized operator — `(OR (SUBJECT "a") (SUBJECT "b"))`. A flat `(A OR B)` fails with `BAD Could not parse command`. Put `SINCE` inside the OR group.
- **Travel keyword choice:** destination names ("japan", "tokyo") typically miss — invite subjects read "Invitation: Flight to Tokyo (UA 131) @ ...". Search flight / Invitation / airport codes (EWR, HND, JFK, DPS) / airline codes (UA, JAL, NH, KPM).
- **Flight duration:** never trust a calendar event's displayed span across timezones — a 10:00am EWR → 1:35pm HND invite displays as 16h35m but the flight is 14h35m. Convert both ends to UTC (departure local→UTC, arrival JST etc.→UTC) and subtract.
- **Missing source is fine to state:** if the booking detail isn't in this mailbox (e-ticket went to the personal account), answer from the calendar invite and say the source is limited.
