# UniFi Protect & occupancy device map (house)

Person-detected sensors (AI person detection, not raw motion):
- `binary_sensor.kitchen_counter_person_detected` — G6 Instant, kitchen counter
- `binary_sensor.front_living_room_person_detected` — G6 Pro 360, living room
- `binary_sensor.g6_instant_person_detected` — G6 Instant, mud room hallway
- `binary_sensor.g6_turret_person_detected` — G6 Turret
- `binary_sensor.front_doorbell_person_detected`, `binary_sensor.office_doorbell_person_detected` — doorbells

Kitchen (verify live before trusting this — cameras change; a Tapo C120 integrated into Protect via third-party support also appears here, with `platform: unifiprotect` in HA, so entity platform alone does not prove a camera is native Ubiquiti):
- `camera.g6_instant_high_resolution_channel_2` — mounted high at the island's right end, fisheye, tilts left/back. Sees: island, back counter + sink, dining table, left window wall. Blind spots: cooktop, fridge, right side of room, far side of the island, floor. IR/night-vision mode = monochrome snapshots.
- `light.smart_wi_fi_dimmer_switch` — kitchen ceiling lights (smart dimmer; on-level 255).
- `binary_sensor.bthome_sensor_2ff7_motion` — battery PIR in the kitchen (its lux sensor: `sensor.bthome_sensor_2ff7_illuminance`); the blind-spot guard for the off-branch.

Occupancy automations (both live, verified):
- `automation.g6_kitchen_lights` (id `1745530802207`, mode single) — G6 motion → kitchen ceiling light on.
- `automation.kitchen_lights_auto_off` (id `kitchen_lights_auto_off`, mode restart) — person detection clears → 5-min delay → light off ONLY if the PIR has been off for 60s AND the light is on.
