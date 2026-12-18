# Recurring counter-animal watch on Protect cameras

Ongoing detection of a small animal (mouse) moving on a counter/surface, combining
continuous camera-side smart detection with periodic snapshot review. Use when the user
asks for periodic analysis (e.g. "check every five minutes") instead of a one-off clip look.

## Detection layers, in order of reliability
1. **Native animal smart-detect (real-time).** Cameras with `animal` in
   `smartDetectSettings.objectTypes` detect continuously on-device/server-side. Polling
   Protect events every 5 minutes does **not** create a gap, because the events are
   recorded with timestamps on the NVR. This is the layer that catches a quick dash.
2. **Overlapping video scan every tick (backstop).** Each 5-minute tick exports the
   last ~7 minutes (2-minute overlap with the previous tick = no timeline gaps) at
   low bitrate and diffs frames at 2 fps inside counter ROIs. This catches a fast
   crossing that 5-minute stills miss, at ≤5 minutes alert latency. Prefer this over
   stills (gaps between captures) and over very frequent short chunks (cron cannot
   reliably fire a vision check every 15 s, and per-chunk export/vision cost buys
   nothing the overlap doesn't). Native animal events remain the only instant layer.
   Measured on this NVR: channel 2 (640×360, ~144 kbps) 7-min export ≈ 11 MB in ~1 s;
   channel 0 is 4K/30 fps at ~6.5 Mbps (≈380 MB per 7 min) — scan in LQ, confirm in HQ.

## Camera roles: verify framing before assigning
Pull a live snapshot per camera (`GET /proxy/protect/api/cameras/{id}/snapshot?t={ms}`
via the private-API session) and describe it before trusting the name. Recurring traps:
- A camera labelled for a room may now frame a different area after a move.
- **Counter-height, front-on views are blind directly behind tall appliances**
  (toaster, coffee maker, kettle, knife block): the sightline is parallel to the
  counter, so the gap between appliance and backsplash is hidden. An animal that
  "disappears behind the toaster" is exactly in this blind spot.
- A high wide-angle view sees more counter surface but the same appliance fronts still
  block the strip immediately behind them.
- Fix geometry, not just height: a higher camera **angled down and along the
  backsplash** looks into the behind-appliance gap; merely raising a front-on camera
  does not. The island counter-height camera is still useful for open counter, stove
  top, and appliance fronts.
- Mirrors/reflective surfaces can waste half a frame; foreground objects on the
  camera's own surface (speakers, tablets, baskets) obstruct the near field.
- Third-party cameras in Protect (e.g. Tapo C120): check `objectTypes` — empty means
  no smart detection at all (recording only). Snapshot may HTTP 500 while CONNECTED;
  treat as integration limit, exclude from snapshot-diff until it works, never assign
  it an alerting role.

## Monitor script pattern (Hermes cron monitor mode)
Script: `scripts/mouse_watch.py` (install as `~/.hermes/scripts/mouse_watch.py`).
Each tick it:
1. Logs in (UniFi OS session) using credentials loaded at runtime — from
   `UNIFI_PROTECT_PASS` env or the existing `protect_fetch.py` helper on this host;
   never hard-code a new copy or echo the value.
2. Polls events per camera:
   `GET /proxy/protect/api/events?camera={id}&start={now-6min}&limit=50`,
   keeping `smartDetectZone`/`smartDetect` hits whose `smartDetectTypes` contains `animal`.
3. Exports the last 7 min per camera at channel 2 (LQ) via
   `GET /proxy/protect/api/video/export?camera={id}&start={ms}&end={ms}&channel=2`
   with the `X-CSRF-Token` header (query params, not a POST body; the export pads the
   requested duration slightly, so treat timestamps as approximate). Extracts 2 fps
   frames at 320x180 grayscale plus full-LQ frames, and diffs consecutive frames
   **only inside per-camera counter ROIs** (normalized crops, e.g. Island G6:
   y 0.28-0.62 full width; Kitchen Counter: right counter x 0.55-1.0, y 0.12-0.58):
   - whole-frame mean jump >6 levels -> skip frame (IR cut-over / light switch)
   - ROI change `0.05%-1.5%` (>25 levels/pixel) with >=30% of changed pixels in one
     cell of a 4x2 grid -> candidate (mouse-sized and compact; people are bigger/spread)
   - otherwise quiet. Saves up to 3 candidate frames per camera (deduped >2 s apart)
     to `~/.hermes/cache/scratch/mousewatch/candidates/<camera>_<ts_ms>.jpg`
     (pruned after 2 days); work clips/frames are deleted each tick.
4. Prints `QUIET` (byte-stable) unless something qualifies. Hermes monitor mode
   hashes stdout: unchanged output suppresses the agent run entirely. Busy-evening
   ticks can still fire candidates (people) — that is the price of not missing
   activity-adjacent crossings; the agent filters by vision.

Create the job (note: `--monitor-script` takes a **filename relative to
`~/.hermes/scripts/`** — an absolute/`~` path is rejected):

```
hermes cron create 'every 5m' '<prompt: vision-check the named .prev.jpg frames for a
mouse on the COUNTER — surfaces, behind/beside toaster, stove top, along backsplash;
alert with camera, time, location + snapshot if confirmed/likely; otherwise reply
exactly [SILENT]; do not re-alert one continuous sighting>' \
  --name mouse-counter-watch --monitor-script mouse_watch.py --deliver origin --continuity
```

Test before creating: run the script by hand once (a full 3-camera tick is ~11 s;
`QUIET` or a few candidates during active hours are both fine) and confirm candidate
files land in `candidates/` and work clips are cleaned up. Verify with
`hermes cron list` that the job is active and shows the monitor script.

## Agent prompt essentials (when a tick fires)
- Vision-check only the camera(s) named in the trigger; look for a mouse **on the
  counter** specifically (not floor), including behind/beside the toaster and along
  the backsplash, knowing the behind-appliance blind spots above.
- **Never alert from an LQ candidate alone.** Grainy 640x360 frames make vision
  models hallucinate a mouse from a toaster's shadow or an IR-switch artifact
  (verified false positive). If the LQ frame suggests a mouse, pull channel-0 HQ
  for `ts_ms ±30 s`, extract 1 fps, crop to the counter ROI, and build a contact
  sheet; confirm only if something **appears, moves, or disappears across frames**
  (stationary dark shapes are appliances/shadows). A contact sheet is acceptable
  here as a *verification display after localization*, not as a discovery tool.
- Person/pet/shadow/IR-noise is not a mouse. If HQ verification is unavailable or
  ambiguous, stay silent rather than alerting on the LQ frame.
- Alert once per continuous sighting (continuity context), with camera name, time,
  counter location, and the snapshot attached/saved.
- No mouse -> reply exactly `[SILENT]`, nothing else.

## Honest limits to state to the user
- Alert latency is up to one tick (5 min) plus overlap-window analysis; native animal
  events (instant Protect notifications) are the no-gap, no-latency layer, and only
  on cameras aimed at the travel surface.
- Frame-diff candidates require *change* between 0.5 s frames, so a mouse sitting
  perfectly still (e.g. feeding for minutes) produces no candidate. If suspicion
  persists with no candidates, run the offline MOG2 scan in
  `references/protect-footage-export.md` (small persistent blobs included) instead
  of repeating the diff.
- Behind-appliance strips remain blind from front-on views regardless of polling
  frequency — repositioning (high, angled along the backsplash) beats faster polling.
- Third-party cameras without smart-detect contribute footage only, and only if
  their snapshot/export path works.
