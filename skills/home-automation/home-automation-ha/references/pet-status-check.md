# Pet status check (Whiskey, the dog)

The house has **no pet tracker** (no collar, no pet-labeled entity) — "where/what is the dog doing" is answered from cameras + barking sensors, and the honest answer is often "not in any frame; must be in a dead zone".

## HA signals
- Barking detectors, all `binary_sensor.*_barking_detected` (off = quiet):
  - `front_living_room_` (G6 Pro 360), `kitchen_counter_` (G6 on counter), `g6_instant_` (mud room), `g6_turret_` (office).
- G6 person-detection AI does NOT count the dog as a person — don't use person sensors for pet presence.

## Camera sweep (indoor coverage, all UniFi Protect)
Snapshot via `GET /api/camera_proxy/<entity_id>` + Bearer header (see SKILL.md snapshot-fetch note); downscale to ≤1000px for vision.
- `camera.g6_instant_high_resolution_channel_2` — kitchen: island, floor, dining nook (left wall occluded by camera mount)
- `camera.g6_pro_360_high_resolution_channel` — front living room: dining set, sofas, fireplace (fisheye)
- `camera.g6_turret_high_resolution_channel` — office/media room: desk, speakers, TV, printer
- `camera.g6_instant_high_resolution_channel` — mud room: glass door to patio, hallway, storage corner
- `camera.kitchen_kitchen_tapo_high_resolution_channel` — kitchen Tapo: proxy 500s (stale stream); `camera/snapshot` doesn't recover it — skip, the G6 kitchen cam covers the same room
- Outdoor: `camera.g4_doorbell_pro_poe_high_resolution_channel` = front porch/street; `..._2` = office/side porch + front yard/street

## Interpreting
- Barking ON in a room = the dog is in that room — snapshot that camera and send the image to the user.
- Not in any frame + all barking off = probably in a dead zone: bedrooms, upstairs, or behind closed doors (likely napping).
- Always state which cameras were checked and which dead zones remain. "No dog in frame" ≠ "found" — never imply certainty the cameras can't give.
