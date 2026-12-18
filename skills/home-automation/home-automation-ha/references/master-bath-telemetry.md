# Master bath: shower/exhaust telemetry & calibration data

Data files: `~/.hermes/cache/bath_watch.csv` (5-min logger, columns `ts,humidity_pct,temp_f,exhaust,kohler`) and `~/.hermes/cache/scratch/bath_decay.csv` (2-min decay capture: `ts,humidity_pct,temp_f,exhaust,kohler_shower`). Decay captures stop automatically when humidity < 55% or after 5h; fan test log: `~/.hermes/cache/scratch/fan_test.{csv,log}`.

## Sensor behavior (empirical)
- The Aqara TH sensor **reports on change, not on a fixed schedule** — repeated values in a CSV are stale reads, and a genuinely flat line means "no change" (a real effect arrives instantly when it happens). Consequence: any 24h gap of unchanged readings is normal; a sudden flat stretch right after an event is not noise.
- The same change-based reporting means **fine-grained samples can miss short transients**: a few minutes of rapid change between samples can collapse to one reading, and a short event between two samples leaves no trace at all. When measuring a transient (shower, fan run), run a 1–2-min capture in the background rather than trusting the 5-min logger.
- Baseline in this room: ~48–50% RH after ventilation, rising toward ~60% before a shower; 71–72°F temp in October.

## Shower signatures (2 verified showers, Oct 10)
- Humidity: ~48–50% → ~90–92% in 1–2 min; holds ~90% for ~20 min after the shower ends; decays over ~4–5h (fan OFF) back to ~60%.
- Temp: +4–6°F during the shower, normalizes within ~1h.
- Exhaust automation (`mb_exhaust_kohler_dtv`): fan on the same second as shower-on, off 10 min after shower-off (mode: restart; `choose` on `trigger.to_state.state`).
- A humidity drop with no temp spike = ventilation/window (not a shower). An exhaust blip with no humidity move = not a shower either.
- **The 10-min after-run is provably short** — in both observed showers humidity was still ~88–92% ~12–25 min after the fan stopped. The fan's own contribution to decay is UNMEASURED: every logged fan run coincided with an active shower, so fan-off decay curves include the fan's last 10 min. Don't report fan efficacy from this data.

## Fan null test (run once, 15 min, no shower, dry room 49%)
- Zero humidity movement in 15 min of fan running. Expected physics, not a dead fan: a fan can only move moisture below its ambient baseline. To measure real drying rate, run the fan in a wet (post-shower) room with no active shower — that's the open question for the next sensor-driven automation redesign (fan-on on shower OR humidity ≥ ~70%; fan-off when humidity ≤ ~55%; 60-min max). User wants more decay data first — do not build ahead of it.

## Kohler DTV+ outages
- Brief (~30s) `unavailable` blaps self-heal; sustained outages (seen: ~12h) are fixed by the user power-cycling the DTV. Verify `sensor.kohler_dtv_controller_connection`/`valve_1_connection` = `conn` before promising shower detection will fire. While `unavailable`, the exhaust automation is blind to showers — the TH humidity sensor is the only shower witness, and the fan won't auto-start.
