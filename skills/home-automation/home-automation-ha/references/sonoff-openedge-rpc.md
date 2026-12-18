# Sonoff OpenEdge console RPC + Kohler DTV+ entities

## Sonoff OpenEdge console (MINI-1GSP and the 2026 OpenEdge family)

Devices in this generation serve a Svelte console on **port 80 only** (no separate API port; old `/cgi-bin/get_status.cgi` 404s). It talks over **`ws://<host>/rpc`** — JSON messages, not JSON-RPC-as-a-verb.

**Message envelope** (all calls):
```json
{"jsonrpc":"2.0","id":1,"method":"Component.Method","params":{},"src":"web","auth":{...}}
```
Method names are `Component.Method`: `Sonoff.*`, `System.*`, `Ota.*`, `Upgrade.*`, `Switch.*`, `Meter.*`, `Timer.*`, `WiFi.*`, `Matter.*`, `WebSocket.*`, `MQTT.*` (full list is extractable from the page's JS — grep the downloaded HTML for `C2=`).

**Auth (digest):**
- Unauthenticated, protected calls return `error.code 401` with a JSON-encoded challenge in `error.message`: `{auth_type:"digest", nonce, nc, realm, algorithm:"SHA-256"}`.
- The console signs with **username `admin`** (not the mDNS name), **realm = the challenge's `realm`** (which is the device's `id`, e.g. `sonoffmini1gsp-<mac>` — NOT `device_id`), HA1 = SHA-256(`user:realm:pass`), HA2 = SHA-256(`<Component>:<Method>`) (split on the first dot), response = SHA-256(`HA1:nonce:nc:cnonce:auth:HA2`), with a fresh random 16-char cnonce per call.
- The `auth` object: `{username, realm, nonce, cnonce, nc, response, algorithm:"SHA-256"}`.
- **`Sonoff.GetDeviceInfo` needs no auth** — it's the fast way to get model, installed `ver`, IP, MAC, `auth_domain`.

**What to pull:** `Sonoff.GetDeviceInfo` (firmware `ver`), `System.GetStatus` (uptime, timezone), `Ota.GetConfig` (auto-update on/off + window), `Upgrade.GetStatus` (`idle`/in-progress).

**Practical notes:**
- Python `websockets` lib is available on the Mac (v12) — a ~40-line script does the whole handshake.
- The device's mDNS name (`*.local`) resolves from the Mac; use the LAN IP after resolution for stability.
- HA's firmware `update.*` entity for these devices can be stuck at `unknown` with `latest_version: null` — the device's own RPC is the source of truth.
- The console is LAN-writable (reboot/factory-reset inside) — if its auth is default-ish, suggest the user change the password.

## Kohler DTV+ (master bath shower) — HA entity map

Paired via the Konnect bridge (`device_tracker.kohlerdtv`; connection sensors `*connection` = `conn`). All under the `kohler` namespace:

- **`binary_sensor.kohler_shower_status`** — shower running; **verified live** (goes on when a valve opens — user's first use was valve 5, Left Hand Held). Automation trigger of record. The DTV+ also exposes 6 valves: `valve.kohler_dtv_valve_1_outlet_1..6` = Midle Shower, Right Shower, Right Hand Held, Left Shower, Left Hand Held, Body Spray, plus per-outlet `binary_sensor.kohler_valve_1_outlet_*` — use a specific valve as the trigger only if the user wants the fan to ignore certain outlets (e.g. body-spray quick rinses).
- `climate.kohler_shower` + `water_heater.kohler_shower` — shower state (off/on).
- Buttons: `kohler_dtv_massage_toggle`, `kohler_dtv_sync_time`, `kohler_dtv_reset_controller_faults`, `kohler_dtv_reset_konnect_faults`, `kohler_dtv_check_for_updates`.
- Firmware sensors: `kohler_dtv_controller_firmware`, `kohler_dtv_valve_1_firmware`, `kohler_dtv_user_interface_1_{graphics,os,language,touchpanel}_firmware`; `update.kohler_update` for updates.
- Media: `media_player.master_shower` (Wiim Pro) plays the shower speakers.

**Failure modes (observed, Oct 2026):** brief (~30s) `unavailable` flaps self-heal on their own — no action needed. Sustained outages (one ran ~12h) are fixed by a **physical power cycle of the DTV** (the user does this; the Konnect bridge reconnects on its own and `controller_connection`/`valve_1_connection` return to `conn`). The DTV-side `*connection` sensors report the outage from the DTV's perspective, not the bridge's. While the DTV is `unavailable`, `binary_sensor.kohler_shower_status` is blind and the exhaust automation cannot fire on shower detection — the master-bath TH humidity sensor is the only shower witness then, so the fan won't auto-start until the DTV is back (see `master-bath-telemetry.md`).

## Master bath exhaust (SONOFF MINI-1GSP)

- Entities: `switch.master_shower_masterbath_exhaust` (live) + full power/voltage/energy sensor family; a dead duplicate `_2` family from the first pairing (unavailable — report, don't auto-fix).
- Automation `mb_exhaust_kohler_dtv` (entity `automation.master_bath_exhaust_kohler_dtv_shower`): DTV+ shower on → fan on; shower off → 10 min then off; `mode: restart` so re-entering mid-delay restarts the timer. `choose` branches compare `trigger.to_state.state` (see SKILL.md — the first version used `trigger.to` and silently never fired the actions).
- Device: `MBExhaust-1GSP.local` (10.0.10.167, MAC ac:a7:04:51:da:34); console auth on (user-given password); auto-update enabled, window 2:00–4:00; TZ America/New_York.
