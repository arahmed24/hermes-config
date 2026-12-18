---
name: "home-telemetry-collectors"
description: "Home data loggers: what runs, where data lands, query."
---

# Home telemetry collectors

Home monitoring is four launchd jobs on the Mac (`~/Library/LaunchAgents/com.openclaw.*.plist`) feeding **one local SQLite DB**: `~/.openclaw/workspace/data/ha/ha.sqlite3`. Nothing is uploaded or synced anywhere — the data lives only on this Mac. (The `data/ha/` folder name means Home Assistant; it also holds the Emporia energy tables.)

| job | schedule | source | lands in |
|---|---|---|---|
| `emporia-collect` | daily 4:30 AM + at boot (3-day window) | Emporia Vue3 monitor | `emporia_daily` (day/circuit/kWh) |
| `ha-collect` | every 15 min | Home Assistant `192.168.1.221:8123` | `readings`, `climate` |
| `ha-prune` | daily | — | trims old rows |
| `kohler-watch` | every 30 s | Kohler DTV+ (`10.0.10.166`) | `data/kohler/` logs; Telegram alert on dropout/fault/reboot (60-min cooldown) |

Collector health: tail `data/ha/emporia-collect.log` (last upserted window) and the `*.err` files (traceback on failure). Freshness check = `max(ts)` / `max(day)` per table vs today.

## Emporia circuits (Vue Monitor "Main Panel")
- `Mains_A` + `Mains_B` = whole-house draw; whole-house daily = sum of both.
- `Branch_1..4` = ACs, `Branch_5` = EV charger, `Branch_6/7` = HVAC.
- Tools: `tools/emporia/emporia.py` (Cognito auto-refresh; device list) and `emporia_log.py collect [--days N]` (upserts daily kWh). Run both with `/usr/bin/python3`.
- The proven read path is the `emporia_daily` table. The per-circuit current-power REST endpoints are not a stable path — don't build on them.

## Querying the DB
```python
import sqlite3
con = sqlite3.connect("/Users/openclaw/.openclaw/workspace/data/ha/ha.sqlite3")
# tables: readings, climate, emporia_daily (day, circuit, kwh), weather_daily
```
Group `emporia_daily` by `day` and sum Mains_A+Mains_B for a whole-house daily figure.

## Pitfalls

- **HA 401 ≠ revoked token.** Two token copies exist: `workspace/secrets/ha-token` (the one `ha.sh`/`ha_log.py` actually read — currently valid) and a stale duplicate `~/.openclaw/secrets/ha-token.txt` (401). Always test the exact file the tool reads before asking the user to mint a new token. HA box: `192.168.1.221:8123`.
- The Emporia Cognito access token in `emporia-token.json` expires routinely but auto-refreshes via its refresh token — a stale `exp` field is NOT a broken credential; run the tool and let it refresh.
- Never broad-recursive-grep `~/.openclaw/workspace` — it stalls (multi-MB sqlite, media caches). Narrow to specific subdirs or use the ripgrep-backed search tool per directory.
- **Google Calendar re-auth (companion to `manage-google-calendar-events`, which is user-owned — recommend `hermes curator adopt` before patching it).** When gcal fails with "token revoked"/`InvalidGrant`: `/usr/bin/python3 tools/gc/gcal.py auth-link` prints a PKCE consent URL (redirect `http://localhost`) and stashes the verifier in `secrets/gcal-pkce.json`; user opens it on their phone, taps Allow, then the phone lands on "localhost refused to connect" — the EXPECTED end state, not a failure. The user copies the full address-bar URL (`?code=...&state=...`) and pastes it back; `gcal.py auth_code "<pasted>"` finishes the exchange (chmod 600). Links go stale after ~10 min — regenerate on a state mismatch. Run gcal with `/usr/bin/python3` (only it has the google libs) — the script is not executable.

## Related: Gmail access
Gmail read/send for the assistant mailbox `asifopenclaw24@gmail.com` goes through `tools/gmail.py` (app password in `~/.openclaw/secrets/`). Sends go out as the assistant, not Asif — disclose before sending. App passwords cover IMAP/SMTP only; the Calendar API needs the OAuth flow above.