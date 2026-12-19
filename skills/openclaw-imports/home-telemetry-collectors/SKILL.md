---
name: "home-telemetry-collectors"
description: "Home data loggers: what runs, where data lands, query."
---

# Home telemetry collectors

Home monitoring is four launchd jobs on the Mac (`~/Library/LaunchAgents/com.openclaw.*.plist`) feeding **one local SQLite DB**. The `com.openclaw.*` labels are historical — these jobs are the Hermes assistant's OWN telemetry, not the old OpenClaw runtime (that npm package was removed 2026-09-24; `~/.openclaw/` as a directory name is just a data-dir legacy). Never delete these plists.: `~/.openclaw/workspace/data/ha/ha.sqlite3`. Nothing is uploaded or synced anywhere — the data lives only on this Mac. (The `data/ha/` folder name means Home Assistant; it also holds the Emporia energy tables.)

| job | schedule | source | lands in |
|---|---|---|---|
| `emporia-collect` | daily 4:30 AM + at boot (3-day window) | Emporia Vue3 monitor | `emporia_daily` (day/circuit/kWh) |
| `ha-collect` | every 15 min | Home Assistant `192.168.1.221:8123` | `readings`, `climate` |
| `ha-prune` | daily | — | trims old rows |
| `kohler-watch` | every 30 s | Kohler DTV+ (`10.0.10.166`) | `data/kohler/` logs; Telegram alert on dropout/fault/reboot (60-min cooldown) |

Collector health: tail `data/ha/emporia-collect.log` (last upserted window) and the `*.err` files (traceback on failure) — but `*.err` files can be polluted with unrelated output (Xcode license text has appeared in `emporia-collect.err`); the authoritative freshness check is `max(ts)` / `max(day)` per table vs today, cross-read with the `.log`.

## Emporia circuits (Vue Monitor "Main Panel")
- `Mains_A` + `Mains_B` = whole-house draw; whole-house daily = sum of both.
- `Branch_1..4` = ACs, `Branch_5` = EV charger, `Branch_6/7` = HVAC.
- Tools: `tools/emporia/emporia.py` (Cognito auto-refresh; device list) and `emporia_log.py collect [--days N]` (upserts daily kWh). Run both with `/usr/bin/python3`.
- The proven read path for daily energy is the `emporia_daily` table. For intraday per-circuit power (leg/branch hunting), the C-API minute endpoint `/v1/devices/energy-monitors/circuits/usages/power?...&power_resolution=MINUTES&circuit_ids=...` works — recipe and pitfalls in `home-automation-ha` `references/emporia-vue.md`.
- The Emporia account has a **second device: WAT001, a 16-circuit submeter (gid 626938)** — channel 5 = the same EV charger, channel 11 = lab server rack (~60% of house floor). It is queryable directly from the **cloud AppAPI** (email/password login via pyemvue — a different auth path than the Cognito collector) for monthly/daily kWh per channel. Recipe + PSEG RS3P TOU rates + EV usage profile: `references/emporia-pseg-tou.md`.

## Querying the DB
```python
import sqlite3
con = sqlite3.connect("/Users/openclaw/.openclaw/workspace/data/ha/ha.sqlite3")
# tables: readings, climate, emporia_daily (day, circuit, kwh), weather_daily
```
Group `emporia_daily` by `day` and sum Mains_A+Mains_B for a whole-house daily figure.

`climate` table columns: `ts, room, hvac_mode, preset, target_temp, current_temp` — **there is no `entity_id` column**: the two real Aqara hubs appear as `room` = `living_room_climate` / `guest_room_climate` (don't query this table by the `climate.thermostat_hub_w200*` entity names). `hvac_mode` = off across a window while presets cycle (sleep→home) = the ACs are dormant; confirm actual AC consumption against `emporia_daily` Branch_1–4 (reads ~0 kWh on mild-weather days) before answering "did it use electricity".

**Monthly/seasonal baseline:** group by `substr(day,1,7)` and report per month: whole-house total, non-EV (= total − Branch_5), AC (Branch_1–4), HVAC (Branch_6/7). If the collector started mid-month, divide by days-present and project to a full month before averaging. House baselines (as of Oct 2026, 101 days collected): ~29,000 kWh/yr; daily median 82 kWh; winter ~53/day → August ~99/day; EV 170–405 kWh/month.

## Cron watcher scripts

Standalone watcher scripts under `~/.hermes/scripts/` (e.g. `w100_watch.py` — appends every Aqara W100 office temp/humidity/battery change to `~/.hermes/cache/w100_office_watch.csv`, state in `w100_watch.state`) are run by cron jobs every 10 min. A 3-hour gap in the CSV rows means the job stopped firing, not that the sensor went quiet — the script writes a row on every run because the timestamp always differs.

## Pitfalls

- **Scripts that hardcode `/Users/openclaw` break after the home-dir migration.** The host home is now `/Users/arahmed`; `/Users/openclaw` no longer exists, so any watcher reading `openclaw` secrets/cache paths dies with `FileNotFoundError` (bit `w100_watch.py` 2026-12-18; the cron job's prompt text also still says `cd /Users/openclaw`, which is harmless as long as the script itself self-locates). Fix: derive paths from `os.path.expanduser('~')` in every script instead of a literal home directory. Also verify whether a run failure is the script or the Hermes runtime — `RuntimeStoreError: invalid_params` in `~/.hermes/cron/output/<jobid>/*.md` is an infra error, unrelated to the script, so `failure_streak` on a job can be non-zero even when the script is fine.

- **Don't trust the session's date label over the data.** `readings`/`climate` `ts` is UTC (`...Z`), and a long session's "today" label can lag a day while the collectors keep writing. Before labeling an `emporia_daily` row "today/yesterday", cross-check `max(ts)` in `readings` or `climate` — the DB's newest timestamp is ground truth for the clock.

- **Emporia `trend` "surprise" line over-counts on EV-charging days.** `_day_series` computes `baseline = total − hvac − ev` (EV *is* excluded from baseline), but the last-3-days `expected` line (script line ~192) is `base_p + hvpc_p*cdd` — it never adds EV back, while it compares against `total` (which *includes* EV). So a day with heavy EV charging (Branch_5) shows a large false "surprise" (+25, +55 kWh) when the real non-EV overage is small (+3–6). Before reporting a "surprise day," recompute: `non_EV = total − EV_circuit` and compare that to the expected. EV (Branch_5) is spiky 0–52 kWh/day (avg ~15), in bursts: a full ~39–40 kWh charge every few days, occasional top-ups, then flat-zero days — the charging schedule is a permission window, not a daily obligation, so the car only draws when below target. It does NOT explain a rising *baseline* (that already excludes it) — it explains spiky *total* days. On mild-weather days (October: max ~71–78°F) the AC branches (B1–4) read ~0, so when the non-EV total is also at baseline the spike day is fully explained by the EV charge — no AC story. Also, a jump in AC efficiency (kWh/CDD) week-over-week is often an **occupancy/preset shift**, not a failing AC: check the time-weighted effective setpoints per week (tools/ha/preset_setpoint.py) — e.g. GR going from away-heavy (87°) to home/sleep-heavy (78°) legitimately raises AC hours and kWh/CDD on the same weather. HA climate entities for the real Aqara thermostats are `climate.thermostat_hub_w200` (Living Room) and `climate.thermostat_hub_w200_2` (Guest Room); the `climate.living_room`/`climate.guest_room`/`attic` entities are decoys (preset none/eco, not the Aqara hubs). HA history API param is `filter_entity_id` (NOT `match_entity_id`); it returns a list of lists of state dicts.

- **Emporia AppAPI scale windows are asymmetric — read the endpoint docs before composing windows:** `getDeviceListUsages` with `scale=1MON` is the last 1 *month ending at* `instant` (exact calendar month X = query at 00:01 UTC of the FIRST day of month X+1), but `scale=1D` is the *calendar day containing* `instant` — never build "24h ending at X" or time-of-day decompositions from this endpoint. Only `getChartUsage` is sub-daily, and it is gated independently (can return 400/404 while the usage endpoint works). When the chart endpoint is down, TOU period analysis comes from the utility bill (PSEG RS3P splits the month into on/mid/off kWh) plus daily totals — see `references/emporia-pseg-tou.md`.

- **HA 401 ≠ revoked token.** Two token copies exist: `workspace/secrets/ha-token` (the one `ha.sh`/`ha_log.py` actually read — currently valid) and a stale duplicate `~/.openclaw/secrets/ha-token.txt` (401). Always test the exact file the tool reads before asking the user to mint a new token. HA box: `192.168.1.221:8123`.
- The Emporia Cognito access token in `emporia-token.json` expires routinely but auto-refreshes via its refresh token — a stale `exp` field is NOT a broken credential; run the tool and let it refresh.
- Never broad-recursive-grep `~/.openclaw/workspace` — it stalls (multi-MB sqlite, media caches); a `grep -r` across the whole workspace timed out at 180s on a simple 3-pattern search. Narrow to specific subdirs or use the ripgrep-backed search tool per directory.
- **Google Calendar re-auth (companion to `manage-google-calendar-events`, which is user-owned — recommend `hermes curator adopt` before patching it).** When gcal fails with "token revoked"/`InvalidGrant`: `/usr/bin/python3 tools/gc/gcal.py auth-link` prints a PKCE consent URL (redirect `http://localhost`) and stashes the verifier in `secrets/gcal-pkce.json`; user opens it on their phone, taps Allow, then the phone lands on "localhost refused to connect" — the EXPECTED end state, not a failure. The user copies the full address-bar URL (`?code=...&state=...`) and pastes it back; `gcal.py auth_code "<pasted>"` finishes the exchange (chmod 600). Links go stale after ~10 min — regenerate on a state mismatch. Run gcal with `/usr/bin/python3` (only it has the google libs) — the script is not executable.

## Home network & PVE inventory
See `references/home-network-inventory.md` — canonical host/lease inventory file, how to apply user corrections in place, and the four PVE hosts (hestia/ares/athena/ws2202) with their cred files.

## Related: Gmail access
Gmail read/send for the assistant mailbox `asifopenclaw24@gmail.com` goes through `tools/gmail.py` (app password in `~/.openclaw/secrets/`). Sends go out as the assistant, not Asif — disclose before sending. App passwords cover IMAP/SMTP only; the Calendar API needs the OAuth flow above.