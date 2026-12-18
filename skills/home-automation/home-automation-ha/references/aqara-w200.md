# Aqara Thermostat Hub W200 — entity map & app↔HA semantics

## Entities

| Thing | Living room | Guest room |
|---|---|---|
| Climate | `climate.thermostat_hub_w200` | `climate.thermostat_hub_w200_2` |
| Raw temperature | `sensor.thermostat_hub_w200_temperature` | `sensor.thermostat_hub_w200_temperature_2` |
| Humidity | `sensor.thermostat_hub_w200_humidity` (unavailable — dead dup; live twin `sensor.living_room_living_room_thermostat_humidity`) | `sensor.thermostat_hub_w200_humidity_2` |
| Occupancy | `binary_sensor.thermostat_hub_w200_occupancy` (unavailable; live twin `binary_sensor.living_room_living_room_thermostat_occupancy`) | `binary_sensor.thermostat_hub_w200_occupancy_2` |
| Hold time (min) | `number.thermostat_hub_w200_hold_time` (unavailable) | `number.thermostat_hub_w200_hold_time_2` (60) |
| Sensitivity | `number.thermostat_hub_w200_sensitivity` (unavailable) | `number.thermostat_hub_w200_sensitivity_2` (2) |
| Firmware / identify | `update.thermostat_hub_w200_firmware(_2)`, `button.thermostat_hub_w200_identify_*` | same |
| Air-handler power | `sensor.living_room_air_handler_power_minute_average` | find in states dump |

Climate attributes: `hvac_modes=[off,heat,cool,heat_cool]`; `preset_modes=[home,away,going_to_sleep,sleep,vacation,none]`; `supported_features=403` (target_temp_low/high writable); `temperature=null` — it's a band thermostat, single target unsupported.

## App ↔ HA semantics (what the user sees vs. what's true)

- The dial showing "68°F ~ 79°F" = the `heat_cool` **target band** (`target_temp_low/high`), not a range slider. Unit cools when the raw sensor crosses the HIGH target, heats when it drops under the low. "Running at 78°F with band 68–79" = raw sensor already crossed 79 while the display still showed 78 (display lag) — cross-check the raw sensor before answering.
- The **"2 Hour" card** = the **hold-time setting's default label**, not an active override. Confirm via `preset_mode`: `home` = schedule active, no override; `none`/explicit mode = override in force.
- **Runtime chart** (app "HVAC Runtime") = compressor minutes per day. Corroborate with air-handler power: <~30W ≈ fan/idle, clearly higher ≈ compressor engaged.
- Occupancy `off` = nobody home; schedules/presets may key off it.

## Known issues

- Living-room NEW-family entities (humidity, occupancy, hold_time, sensitivity, identify#4) are `unavailable`/`unknown` — re-pair leftovers; the older `living_room_*` duplicates are the live ones. Any automation keyed to the new names is silently blind. Fix = re-pair the device in the Aqara/Mi integration (only if asked).
- `w200-thermostat-watch` cron (30 min, monitor-script `w200_thermostat_watcher.py`, baseline pre-seeded) alerts only on: temp band crossing ABOVE the high target, sustained compressor, HA offline ≥3 ticks, or changed targets/preset. Silent on 2°F in-band jitter and fan/idle flaps. Script lives in `~/.hermes/scripts/` — do not duplicate it elsewhere.
