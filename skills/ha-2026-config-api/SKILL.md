---
name: "ha-2026-config-api"
description: "HA 2026.8+ config API. Use when creating HA automations."
---

# Home Assistant 2026.8+ config API (verified on 2026.9.3, Asif's home HA)

The 2026.8/2026.9 releases restructured the config API. Everything "classic" from pre-2026 guides is broken:

## Creating/updating YAML automations (the thing you do most)
- **REST**: `POST /api/config/automation/config/{id}` with the full automation YAML as JSON body. Validates, writes `automations.yaml`, and auto-reloads just that one automation (`{"result":"ok"}` = success+reloaded). No separate reload step.
- `GET` same URL = read back; `DELETE` same URL = remove. `id` = the automation's `id:` field (must be in the config, else you can't target it).
- Other components follow the same pattern: `/api/config/{component}/config/{key}`.
- **Old websocket commands are gone**: `config/automation/config/list|create`, `config/script/*`, `config/config_entries/*` → all `unknown_command`. Old REST `/api/config/...` paths 404.

## Websocket API changes (2026.9)
- **Auth message must NOT include an `id`**: send exactly `{"type":"auth","access_token":"..."}`. With `id` → "not a valid option at 'id'".
- `trace/list` = `{type, domain, item_id}` (item_id = object id, i.e. entity_id minus domain prefix). `trace/get` adds `run_id`. Old names (`object_id`, `automation/trace/*`) gone.
- `logbook/get_events` = `{type, start_time, end_time?, entity_ids?, device_ids?}`. Old `logbook/list` gone.
- Read-only automation config: `automation/config` with `entity_id` (top-level field, not `payload`) — `require_admin`.
- History REST: `/api/history/period/{start}?filter_entity_id={eid}&res=30` (param is `filter_entity_id`, NOT `filter`).
- `/api/devices`, `/api/config/core`, `/api/areas` — 404. Use websocket registries: `config/device_registry/list`, `config/entity_registry/list`, `config/area_registry/list`, `config/config_entries/list` (all still work).

## Trigger schema rename (broke a live automation silently!)
- State triggers: conditions must test `trigger.to_state.state` (and `from_state`), NOT `trigger.to` / `trigger.from`. Old keys no longer exist → `{{ trigger.to == 'on' }}` silently evaluates false → **choose-matches-nothing → automation fires but does nothing, no error, no stored trace**.
- Triggers stored as `triggers:` (list, `trigger:` key each) — classic `trigger:`/`action:`/`condition:` singular keys still accepted via backward-compat rename, but new configs should use `triggers`/`actions`/`conditions`.

## Service-call gotcha (bit us live)
- Calling the wrong-domain service on a light (`switch.turn_off` on a `light.*` entity) returns **HTTP 200 and silently does nothing** (HA auto-redirects `switch.turn_on`→`light.turn_on` sometimes but not reliably for off). Always use the entity's actual domain for the service. Verify with a read-back of `last_changed` after any command — 200 ≠ effect.

## Kitchen light system (built 2026-09-21)
- 3 fixtures: ceiling = `light.smart_wi_fi_dimmer_switch` (TP-Link via Matter), counter = `light.counter_light` (TP-Link) + `light.counter_lights` (SmartThings) — same ES20M, drive both, island = `light.kitchen_island_lights` (Tapo 3-way via Matter). Orphan `light.tp_link_smart_dimmer_c6c3` = 2nd SmartThings view of the counter dimmer — excluded from automations.
- 3 automations (ids `kitchen_lights_auto_on` / `_auto_off` / `_sweep`): auto_on = G6 motion OR PIR (`binary_sensor.bthome_sensor_2ff7_motion`) → counter only, any time; auto_off = no person 5m + PIR quiet 60s → all three off; sweep = every 5m, same conditions → all three off. Person sensor = `binary_sensor.kitchen_counter_person_detected` (G6 AI, not motion). G6 = `camera.g6_instant_high_resolution_channel_2` (mounted at island end, right ~40% of frame occluded — can't reliably confirm counter strip visually).

### Input helpers (input_number / input_datetime / input_boolean) — 2026.9
- Create: websocket `<domain>/create` with fields at the **top level of the message** (NOT nested in `data` — a `data` key is ignored and yields "not a valid option at 'data'" / required-key errors). `entity_id` is **rejected** ("not a valid option"); HA slugs it from `name` (`Guest+Office zone day setpoint` → `input_number.guest_office_zone_day_setpoint`).
- Delete: `<domain>/delete` with `<model>_id` at top level (e.g. `input_number_id`), NOT `id`. List: `<domain>/list`.
- Set value service: `input_number.set_value` (not `set`).
- input_datetime fields: `name`, `has_time`, `has_date`, `initial` ("HH:MM"). State format = `HH:MM:SS`. input_number state = string ("70.0").

## Automations config API details (2026.9.4, confirmed live)
- Keys: singular `trigger`/`condition`/`action` = single object; plural `triggers`/`conditions`/`actions` = lists. The `if` action = `{'if': <template-string>, 'then': [...], 'else': [...]}` as **sibling keys** (`if` is a template STRING, not a condition dict; `if`+`then` must be siblings, `else` optional). Multi-line Jinja in `if` works fine if it's a valid single template (no `{% set %}` wrapped inside `{{ }}`). `disabled` is NOT a valid config key via this API.
- Config API reads/writes only **config-file (YAML)** automations; UI-created (storage) automations → 404 at `/api/config/automation/config/<id>` even with the entity id.
- Template gotcha: `states('x.y')` returns the **value string only** — no `.last_changed`/`.attributes`. `state()`/`statesattr()` don't exist in 2026.9. To measure time-since-state-change inside a template, use a counter (bump a helper every N min) instead of datetime math on `last_changed`.

## Config API writes only YAML-file automations; stored (UI) ones are read-only
- `GET/POST /api/config/automation/config/{id}` covers only automations in `automations.yaml`. **Stored/UI automations 404 there** (no list endpoint either; GET without id = 404 on 2026.9.4). All old WS write commands are gone (`automation/create|update|delete|list` → unknown_command); only read `automation/config {entity_id}` remains (works for both YAML and stored).
- **Editing a stored automation = not possible via API on 2026.9.4.** To gate a family of stored automations, create a helper + an orchestrator automation that toggles them via the `automation.turn_on`/`turn_off` services (targets a list of entity_ids) on the helper's state change — deployed as `office_fan_master_switch` + `input_boolean.office_fan_auto_enabled` on 2026-10-07. `mode: single`, condition `is_state(helper,'on')` → then/else branches.
- The config-route validator **rejects `initial_state` trigger platform** ("Invalid trigger 'initial_state' specified") — state triggers only, via that route.
- Automations created via the config route get entity ids slugged from the ALIAS (e.g. id `office_fan_master_switch` → entity `automation.office_fan_master_switch_auto_enabled`), not from the id. Look them up in /api/states, don't guess.

## Lovelace dashboards (2026.9)
- List: websocket `lovelace/dashboards/list` (returns `id`, `title`, `url_path`, `mode` — office dashboard url_path = `dashboard-office`, NOT `office`). Read one: `lovelace/config` with `url_path` + **`force: true`** (without force → "No config found"; the command also requires a numeric `id` field ≥ 1 — the *request's* id, not the dashboard id). **The `result` IS the dashboard config object (`{'views': [...]}`) — not wrapped in a `config` key** (that wrapper shape was pre-2026.9). Save: `lovelace/config/save` with `config` (full dict) + `url_path` — **requires admin** (Asif's token has it). Old `lovelace/dashboard/list` and `lovelace/resources/list` are gone/empty.

## 2026.10.3 changes (verified live 2026-10-24)
- **WS auth is a 2-step challenge**: connect → read `auth_required` first → THEN send `{'type':'auth','access_token':...}` (no id) → `auth_ok`. Reading only the first message and asserting auth_ok fails.
- `input_datetime.set_time` is GONE → `input_datetime.set_datetime` (fields date/time/datetime/timestamp, all optional; time-only helper takes `time: 'HH:MM'`). Response returns the new state object.
- `/api/services` shape changed: per-domain `services` is now a DICT `{name: {fields, target}}`, not a list.
- `template.render` service is GONE (no `template` domain). To test template logic: simulate the inputs (set helpers) + trigger the real automation, or a probe automation.
- REST `/api/config/{component}/config/{key}` does NOT cover input helpers (404) — WS `<domain>/create|delete|list` is still the only helper route (create confirmed working 2026.10.3).
- `trace/list` returns `[]` even right after runs — traces not retained; verify behavior by state, not traces.
- **Pre-heat radiant system (guest+office zone, built 2026-10-24):** `input_datetime.guest_office_zone_preheat_start` (06:00) — zone_control uses the DAY setpoint from preheat_start through day_end (isday = in-day OR in-preheat); relay still only fires when a room ≥1.0°F below the active setpoint. zone_watchdog stuck-threshold is setpoint-aware (day sp during day window, night sp at night/preheat — fixes old bug where night heating tripped the day-based force-off). Automations live in `/homeassistant/automations.yaml` (ids `zone_control`/`zone_watchdog`; entity ids are slug of the ALIAS: `automation.guest_office_radiant_zone_control`). Config API POST works for these (YAML automations) in 2026.10 too; direct SSH YAML edit + `automation.reload` also works (backup first: `automations.yaml.bak-<tag>`). HA has NO ssh-accessible python on the box; no docker; recorder history is EMPTY for these sensors (no db access to fit ramps — use a Mac-side logger).

## Access for this HA (2026.9.4, VM on hestia)
- Token: `~/.hermes/secrets/homeassistant.txt`; `http://homeassistant:8123`. Token has read `/api/states` + admin for config views/websocket (auth_ok; area/entity/device registries all work). `camera_proxy` works via the entity's `entity_picture` URL (token in that URL). Direct `/api/camera/{id}?token=` 404s — use the `entity_picture` attribute instead.
