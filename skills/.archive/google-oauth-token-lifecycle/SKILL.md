---
name: "google-oauth-token-lifecycle"
description: "Fix expired Google OAuth refresh tokens; mint re-auth links."
---

# Google OAuth Token Lifecycle

When a Google-backed tool (gcal.py, anything using `~/.openclaw/secrets/*-token.json`) fails with a refresh error, do NOT just re-auth by reflex — diagnose which of the three independent credential classes is the casualty, then fix that one.

## The three credential classes (independent — test each)
1. **App password** (`~/.openclaw/secrets/gmail-apppass.txt`) — IMAP/SMTP only. If it still logs in, the *account* is healthy.
2. **OAuth grant** (token file: access + refresh token) — what the Google API clients use. Can be revoked/expired on an otherwise healthy account.
3. **OAuth client** (`client.json`, installed app) — can be unpublished/deleted in Cloud Console; a dead client breaks ALL grants for it.

## Diagnosis order (cheap → expensive, all local)
1. Run the tool's own test verb (gcal: `gcal test`). A bare `RefreshError` is not a transient blip — it's a revoked grant pending proof.
2. **Prove the grant state**: POST the stored refresh token to the token endpoint (client_id/secret from `client.json` `installed`, `grant_type=refresh_token`). `invalid_grant` "expired or revoked" = grant is dead, full stop; any other error = different class.
3. **Probe the consent screen**: GET the auth URL with `client_id` + `redirect_uri` (no code needed). HTTP 200 with the normal "Sign in – Google Accounts" page = client alive and reachable; an unpublished/deleted client shows a distinct error page. This rules out class 3 with zero user action.
4. **Account check**: IMAP login with the app password. Success = account fine; the grant alone is the casualty.
5. **Timeline**: token-file mtime = last successful refresh. A gap of ~7 days between mint and failure is the fingerprint of the next section.

## Known root cause: Testing-mode consent screen
A consent screen in **Testing (unverified)** status makes Google **deterministically expire refresh tokens ~7 days after issuance**. This is policy, not a bug — re-authing re-arms the 7-day clock. The *proper* fix is **Publishing** the consent screen in the user's Cloud Console project (user action: it's his project — give the exact navigation: APIs & Services → OAuth consent screen → Publish App). If the user can't/don't publish, a daily keeper cron is the fallback (below).

## Re-auth flow (one-tap for the user)
`gcal auth-link` prints a PKCE consent URL (state + challenge stored in `gcal-pkce.json`); the user opens it, says Continue, lands on `http://localhost/?code=…&state=…` (browser shows connection-refused — that's expected), pastes the URL back; `gcal auth-code <pasted>` exchanges it and rewrites the token file (chmod 600). Always verify immediately after with the test verb — the auth-code path already does a mini list() check; surface its failure honestly.

## Keeper pattern (daily, no-agent cron)
For any credential with a known expiry: a `--script <name>.py --no-agent` cron (`hermes cron create "0 9 * * *" --name <slug> --script <slug>.py --no-agent --deliver origin`) where the script runs the test verb and prints **empty stdout when healthy** (empty = silent tick, no pre-seed needed) and, only on failure, prints a ready-to-send message containing a FRESH one-tap re-auth link (regenerate at fire time — links embed state/challenge, never reuse a stale one). Live instance: `gcal-token-keeper` (09:00 daily, `~/.hermes/scripts/gcal_token_keeper.py`).

## Pitfalls
- System `python3` on this Mac hits the Xcode license wall (exit 69) — run Google-API scripts with `~/.hermes/hermes-agent/venv/bin/python` (venv has googleapiclient).
- Don't misdiagnose a dead grant as a dead account (or vice versa): the app-password/IMAP check and the consent-screen probe separate the three classes cleanly before spending user taps.
- `manage-google-calendar-events` is USER-OWNED (OpenClaw import, not curator-managed) — patching it via skill_manage is refused; recommend `hermes curator adopt manage-google-calendar-events` if it needs updates.
- Invitation .ics files in the mailbox = the authoritative event data (location/description/attendees); extract via `himalaya message read <id> --raw` → email MIME walk → `text/calendar` part. Google's CalDAV host (`caldav.google.com`) doesn't resolve from this network and consumer Gmail's `/calendar/feeds/` rejects PROPFIND/GET — the Calendar API via the OAuth grant is the only write path.
