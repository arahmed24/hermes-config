# Emporia VUE cloud API (pyemvue) + house circuit map

The house's energy monitoring: VUE003 (Vue3-812) on the main panel (whole-home) + WAT001 16-circuit sub-meter, both reporting under one device_gid (626938). The HA `emporia_vue` integration can drop per-circuit entities (leaving only 3 diagnostics) — query the cloud when the circuit map is needed.

## Credentials
HA config entry `emporia_vue` (scp `.storage/core.config_entries` from hestia, parse on the Mac — the box has no python3 in the SSH shell): `email` + `password`. **Never print them.** `pyemvue` is installed on the Mac (0.18.9; pip reinstall of the pinned version can fail — import the existing one).

## pyemvue 0.18.x API (verified against the live account)
- The class is **`PyEmVue`** — there is no `Vue` export (`from pyemvue import PyEmVue`). No-arg constructor, then `vue.login(username=<email>, password=<password>)` (keyword args). A `.login()` with a different arg shape exits silently with rc 1 — if login "fails" with no traceback, the first thing to check is the class name/args, not the network.
- `get_devices()` → device objects: `.device_gid`, `.model` (VUE003 = VUE main, WAT001 = sub-meter), `.device_name` ("Main Panel"), `.connected`, `.latitude`/`.longitude` (Westfield coords), tariff fields, `.channels`. **Main panel and sub-meter can appear as two devices sharing one device_gid** (this house's do).
- Channel objects: `.name`, `.channel_num` (main total = `"1,2,3"`; a `"Balance"` pseudo-channel = unmetered remainder — **neither is a retrievable chart channel** and neither appears as a channel object from `get_devices()`), `.channel_multiplier` (2.0 on the 240 V circuits), `.channel_type_gid`.
- `get_channel_types()` → gid→name map (18 = "Other" = user-labeled circuit with no classification; the "generator power battery" circuit is type 18).
- `get_device_list_usage(deviceGids=[gid], instant=<datetime>)` — **`instant` must be a `datetime`** (passing `True` → TypeError; `None` works for "now"). The per-channel `usage` value is in the requested energy unit and is **not usable as instantaneous watts** — trust the per-channel **`percentage`** instead (share of whole-home draw; channels + Balance sum to ~100%).
- `get_chart_usage(channel=<channel object>, start, end, scale='1M')` → `(values, timestamps)`; values in the requested unit. The channel must come from `get_devices()`; main-total/Balance 400. When a call 400s, the exception carries the full AppAPI query URL — the parameter names are strict.

## House circuit map (WAT001 sub-meter channels)
| ch | name | notes |
|---|---|---|
| 1 | Living Room AC | 50 A, 240 V (multiplier 2.0) |
| 2 | Guest/Office AC | 50 A, 240 V |
| 3 | Master/2nd floor AC | 50 A, 240 V |
| 4 | Attc AC | 50 A, 240 V |
| 5 | EV Charger | 50 A |
| 6 | Living Room Air Handler | |
| 7 | Guest/Office Air Handler | |
| 8 | Office | |
| 9 | Microwave | |
| 10 | Office outlets | |
| 11 | **generator power battery** | **50 A lab/server circuit** (type "Other") |
| 12 | Main control water heater | |
| 13 | Water heater navien | |
| 14 | (in device profile; never reports usage in snapshots) | |
| 15 | Mudroom Garage | |
| 16 | Guest sitting room | |
| — | 1,2,3 | whole-home main (VUE003) |
| — | Balance | unmetered remainder |

## Minute-resolution power via the C-API (leg / branch hunting)
The pyemvue chart path and the daily `emporia_daily` table are for energy/trends. For intraday hunting ("what is drawing on Mains_B right now / at 3am?"), use the C-API minute power endpoint directly — this is the path that works:
- Tooling: `~/.openclaw/workspace/tools/emporia/emporia.py` exposes `get_tokens()` → `(token, idtok)`, `http(method, path, headers={"Authorization": idtok})`, and `CAPI` base. Tokens refresh from `~/.openclaw/secrets/emporia-token.json`; device `manufacturerDeviceId` comes from `~/.openclaw/secrets/emporia-devices.json` (`devices[0]`).
- Endpoint: `GET {CAPI}/v1/devices/energy-monitors/circuits/usages/power?device_ids=<id>&start=<ISO8601Z>&end=<ISO8601Z>&power_resolution=MINUTES&circuit_ids=Mains_A,Mains_B` (swap in `Branch_1,Branch_2,...` for branches). Timestamps: `YYYY-MM-DDTHH:MM:SS.000Z`.
- Response shape: `success[].circuit_power[].power[]`, each point `{interval:{start,end}, average_power_kw, volts, amps}` — power is **kW** (×1000 for W), and volts/amps are per-leg on Mains_A/B. A 200 with this shape is the success test; an HTTP 400 here usually means a malformed param (resolution string or circuit id), not auth.
- Channels list: `GET {CAPI}/v1/customers/devices/channels` returns a **list of device objects each containing a nested `channels[]`** (`channel_id`, `display_name`, `parent_channel_id`, `channel_num`). Parse the nested list — treating the top level as a flat channel list yields a single item with `circuit_id=None` and breaks every downstream query. `Mains_A`/`Mains_B` have parent `Mains`; branches have parent `null`, so the API does **not** tell you which leg a branch sits on — leg assignment must be inferred by correlation (below), not read off.

### Mains-leg imbalance hunt ("Mains_B is rising — what device is it?")
1. **Quantify the imbalance first:** pull Mains_A + Mains_B minute power for the suspect window and bucket by hour (convert UTC→America/New_York before reporting; the API stamps `Z`). Report per-leg avg W and the B−A delta the other leg doesn't have. A persistent one-sided delta (same sign across most hours) is the unmonitored-load signature already described in SKILL.md.
2. **Pull every branch over the same window** (`Branch_1`…`Branch_16`, MINUTES) and rank by mean W and max W. Then build an hour-of-day profile (avg/max per hour) for the top few — suspects announce themselves by shape: a near-constant high floor around the clock (always-on load: heater, failing PSU, forgotten equipment) vs. step spikes (EV, microwave) vs. cycling (battery charging). Flag a branch whose 24 h floor stays in the hundreds of watts overnight; that shape, not a momentary peak, is the anomaly.
3. **Correlate before attributing:** a branch explains the leg delta only if its steps/floor line up in time with the leg's excess. Align on identical timestamps/windows — never compare a branch sum from one window against mains from another, and never sum hourly totals across mismatched sample counts (that produces nonsensical negative "unmonitored" remainders). Join per-minute, then bucket.
4. **Close physically:** the API cannot map branch→leg or name the device. Confirm by flipping the suspect leg's breakers one at a time while watching the leg reading in the app, or clamp-metering the candidate circuit. Offer a threshold alert (e.g. branch avg over N hours) rather than claiming the culprit from correlation alone.

## "generator power battery" load signature (72 h sample)
Not a generator or a battery: never below ~225–255 W, floor 300–450 W, bursts to ~1.1 kW (~5–6% of samples), evening bump ~655 W at 17:00–18:00, ~10 kWh/day, ≈60% of whole-home draw in the evening. It is the lab rack on the old 50 A "generator/battery" breaker. Renaming it in the Emporia app (e.g. "Lab / Server Room") propagates to the HA entity names.
