# Bluetti AC180 BLE proxy — diagnostics & SoC explanation

House context: the laundry AC180 is visible in HA only over BLE (community `bluetti_bt`, Patrick762/hassio-bluetti-bt, running bluetti-bt-lib 0.1.8), which relays through ESPHome bluetooth proxies. The Zigbee smart plug ("Washer Dryer Bluetti") is the only always-on view of the AC180's wall power.

## Proxy inventory
- **`Bluetti Proxy 8138a4`** — DOIT ESP32, MAC 3C:8A:1F:81:38:A6, ESPHome config `esphome/bt-proxy.yaml` (generic `esp32-generic` bluetooth-proxy package; entities = 2 `button` + 1 `update`, named `bedroom_bluetti_proxy_8138a4_*` from first registration but physically in the **laundry, right next to the AC180**). This is the one the user plugs in and the one that feeds the AC180's BLE.
- **`bluetti-bluetooth-proxy`** — ESP32-C6, MAC 98:A3:16:8E:91:DA, ESPHome config `esphome/bluetti-bluetooth-proxy.yaml` (`esp32c6`, `esp32_ble_tracker` + `bluetooth_proxy` with `connection_slots: 3` — built specifically for Bluetti). User considers it stale / no longer applicable; had zero entities as of 2026-11-03.

## Diagnosing "AC180 unavailable"
All 25 AC180 entities go `unavailable` when the BLE path breaks (the serial sensor also reads zeroed); the plug entities stay live. Checklist, in order:
1. **Proxy alive?** Its `update.*`/`button.*` `last_changed` jumps when it reconnects, and its `.storage/esphome.*` file gains an `api_version`. A button reading `unknown` is normal (buttons only report on press) — do not use button state as the liveness signal.
2. **AC180 powered on?** The station's BLE radio only advertises while the unit is on. A powered-off AC180 is invisible to every proxy — the Bluetti app won't see it either.
3. **Range/placement.** The active proxy must be near the AC180. The `bluetti_bt` config entry data carries the facts: `address` = the AC180's BLE MAC (D1:7E:2F:C8:23:F7), `polling_interval: 20` (seconds), `use_encryption: true`. So once the proxy is in range, entities come available within ~1–2 min of the station powering on — 5+ min dark means out of range or radio off, not slow polling.
4. **Ground truth = the phone app, standing next to the unit.** App sees the AC180 → proxy-side problem (placement, or the generic proxy's connection-relay failing — in that case the C6 board is the stronger candidate to try next to the AC180). App can't see it either → the station's radio is down → full power-cycle the AC180 (long-press power 5 s, wait ~1 min, power on) and re-check after ~5 min.

Dead ends, don't waste time:
- `config/config_entry/reload` and `bluetooth/discover` websocket commands are `unknown_command` on 2026.10.4.
- `.storage/bluetooth.passive_update_processor` only stores decoded KNOWN passive devices (BTHome sensors) — it will never show the AC180's MAC; it is not a discovery log.
- The `home-assistant.log*` files under hestia's `/homeassistant/` are stale (last rotated a year before 2026-11-03); the live log lives in the HAOS core container, not reachable from the core-ssh shell.

## Why the app says 100% and HA says 94%
Both read the same BMS field over BLE: bluetti-bt-lib field 102 (`BATTERY_SOC`, named `total_battery_percent`, raw uint 0–100 — added in lib 0.1.8; the 0.1.7 device map has no AC180 SoC at all). The app's gauge clamps to 100% once the charge cycle completes (all inputs 0 W), while HA shows the raw coulomb-count estimate, which sits ~94 at the LiFePO4 top plateau until the BMS fully balances. Presentation difference, not a fault — the two converge as the battery discharges (below ~90%). If the user wants the app's look on the dashboard, the fix is a template sensor clamping the gauge to 100 whenever AC+DC input power is 0 — do not modify the integration.
