# Office fan / air circulator automation family (all keyed off the office FP2)

Target: `fan.air_circulator` (+ `select.air_circulator_oscillation_direction`). The whole family is **UI/storage automations** → REST `/api/config/automation/config/<id>` 404s on them; read via WS `automation/config` with `entity_id` (see `ha-2026-config-api`). Any edits go through the storage path, not the YAML config API.

## Script: `script.office_fan_auto_speed` (the brain; most automations call it)
- Variables: `temp` = `states('sensor.office_presence_sensor_temperature')` (FP2); `meeting_active` = weekdays 09:25–10:30.
- Speed table: meeting → 30%; else temp <70°F→20%, <73→35%, <76→50%, <79→70%, <82→85%, ≥82→100% (`fan.set_percentage`).
- Only issues set_percentage when the value differs from current (no chatter); 2 s later forces oscillation to "Both".

## Automations (entity id | trigger → action)
- `office_fan_temperature_controller`: any FP2 temp change, 08:00–22:00, presence on, override off → auto_speed script. The main heat-following loop.
- `office_fan_presence_wake_up`: presence off→on, 08:00–22:00, override off → auto_speed (wake on sit-down).
- `office_fan_empty_standby`: presence off for 10 min, 08:00–22:00, override off → 20% (circulation, not off).
- `office_fan_empty_shutdown`: presence off for 30 min, ANY time, override off → off.
- `office_fan_meeting_mode`: weekdays 09:25, presence on, override off → auto_speed (→30%).
- `office_fan_resume_after_meeting`: weekdays 10:30, presence on, override off → auto_speed (back to temp-based).
- `office_fan_night_shutdown`: 22:00, presence off → off (safety net).
- Manual-override trio:
  - `_manual_override_start`: user-initiated change to the fan or oscillation select (template guards: `trigger.from_state`/`to_state` both non-none, state not unknown/unavailable, `context.parent_id is none` = human, not automation), override off → turns `input_boolean.office_fan_manual_override` ON + starts `timer.office_fan_override_timer` 2 h. While on, all auto behaviors above stand down.
  - `_manual_override_end`: `timer.finished` event for that timer → override off (auto resumes).
  - `_cancel_override_when_empty`: presence off for 30 min AND override on → override off + cancel timer + fan off (never leaves it blowing an empty room).

## Caveats for any future work
- Everything (speed, wake, meeting) reads the **FP2**. The Aqara W100 (`office_w100`) is the second office sensor and has disagreed by several °F (watch data: `~/.hermes/cache/w100_office_watch.csv`). Switching the fan to the W100 would mean rewriting the script's `temp` variable — but the W100 has NO presence, so the FP2 `binary_sensor.office_presence_sensor_presence` stays the presence source regardless.
- The fan has no interplay with the radiant zone controller (`automation.guest_office_radiant_zone_control`); each system acts on its own sensor view, so fan-at-standby-while-heat-runs is a possible, uncoordinated state.
