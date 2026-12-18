# UniFi Protect footage analysis (storage-safe)

Use when asked to analyze recorded footage — e.g. trace an animal's entry/exit path
or confirm what happened at a reported time. Footage lives on the Protect NVR
(UNVR). Neither the Mac mini nor HA stores it. Never paste credentials or API
keys into a skill, a reply, or a log line — reference the secret files instead.

## 0. Gate before any download
If the user asks how it would be done first, or raises disk space: read-only
recon only, then present plan + size estimate + cleanup and wait for go-ahead.
Run `df -h` on the Mac mini and on the intended worker before quoting sizes.
Size estimate for a clip ≈ duration_seconds × bitrate_Mbps ÷ 8 (MB). State the
window, the estimated MB range, where files will live, and what gets deleted.

## 1. Identify the exact camera and NVR (HA registries)
SSH `root@192.168.1.221` with `~/.ssh/ha_key`; the HA addon has no python3 —
`cat` the `.storage` file over SSH and parse it on the Mac.
- `/config/.storage/core.config_entries`: entry with `domain: unifiprotect` →
  `data.host` / `data.port` is the NVR the integration actually talks to.
- `/config/.storage/core.device_registry`: camera devices → name, `model`,
  `configuration_url` (`https://<nvr>/protect/devices/<device-id>`).
- `/config/.storage/core.entity_registry`: `camera.*` entities → `platform`.
  Third-party cameras integrated into Protect (e.g. Tapo) still show
  `platform: unifiprotect` — platform does not mean native Ubiquiti.
Confirm with the user when names collide (a Protect camera named "Kitchen"
vs a native one named "Kitchen Counter"). Do not infer model, battery, or
power source from a screenshot or app card — the registry is ground truth.

## 2. Find the time window (HA history)
`GET /api/history/period/<start>?filter_entity_id=<motion-sensor>,<smart-detection-event>&minimal_response`
for the reported window; timestamps come back in UTC — convert to local
before reporting. Caveats:
- Small animals (mice) may trip neither Protect motion nor smart-detect:
  a silent history does **not** mean no footage exists — it means plan a
  wider continuous scan (e.g. reported time ±15 min) and say what that
  bigger window costs in MB.
- `event.*_smart_detection` only fires for smart classes (person/animal/
  vehicle/…); raw `binary_sensor.*_motion_*` is the motion channel.

## 3. Pick a worker the NVR is reachable from
Inter-VLAN routing blocks cross-segment probes (see `unifi-network-ops`).
Check the prober's subnet vs the NVR's before promising anything: the Mac
mini sits on the 10.0.10.x segment and cannot reach an NVR on 10.0.50.x;
medusa (10.0.50.120, same server segment as the NVR, ample space on
/mnt/dockerdata) is the natural worker. Verify with ping + an HTTPS probe
from the worker itself. medusa has curl/python3 but no ffmpeg guaranteed —
check (`which ffmpeg`) and extract frames elsewhere if absent.
- **Processing host vs storage host are different jobs.** When the user
  says to run image processing on the Mac mini, run the OpenCV/ffmpeg CPU
  work there, but keep frames, exports, and clips on the NAS scratch
  (`/Volumes/arahmed/mice-scratch`) — do not write intermediates to the
  mini's internal disk. Export to medusa first if the NVR is only
  reachable from there, then move a narrow window to NAS scratch for
  mini-side processing.

## 4. Auth gate — verify before promising extraction
`GET https://<nvr>/proxy/protect/api/cameras` with header `X-API-Key: <key>`
(key from the unifiprotect config entry; never print it). 200 = proceed.
401 = the stored key is stale/rotated: stop, do not loop retries. Get a
fresh key (Protect UI, with the user's OK) or fall back to the user
exporting the clip in the Protect app and handing over the file. Re-verify
auth returns 200 before any export attempt.

## 5. Export narrow, process, return small
1. Export only the needed window from the Protect API video export endpoint
   (`/proxy/protect/api/video/export?camera=<id>&channel=0&start=<epoch-ms>&end=<epoch-ms>`)
   to the worker, not the Mac mini.
2. Extract frames with ffmpeg at ~1–2 fps, downscaled (~1280 px wide JPEGs)
   so intermediates stay in the low hundreds of MB even for a bad window.
3. Track the subject with **two passes, never one** (see §7):
   (a) a *moving-track* pass — background/frame difference → centroid
   (x, y, t) trajectory, first/last detections at frame edges are the
   entry/exit evidence; and (b) a *stationary-appearance* pass — local-
   contrast dark/light blob detection over time slices, because a feeding
   animal barely moves and a movement-only filter (net-displacement or
   sustained-track thresholds) discards it, while a temporal-median
   background absorbs it into the background. Overlay the trajectory/findings
   on 2–3 keyframes.
4. Hand 6–12 annotated keyframes to vision to name the physical origin/exit
   by scene landmarks (door, baseboard, appliance gap). Trajectory numbers
   alone do not name a place — the image does.
5. Report: timeline, origin, path, exit, and seal-the-entry recommendation.

## 6. Cleanup (part of the job, not an afterthought)
Delete the exported MP4 and frame dump on the worker when analysis is done;
keep only the small annotated images + notes. Re-run `df -h` and report the
net footprint on the Mac mini (should be a few MB of keyframes in Hermes
scratch, which prunes itself). If cleanup cannot be verified, say so.

## 7. Small / stationary animals — the failure modes that produce false "0 tracks"
Use for mice and other small animals in IR or fisheye footage, especially
when the user reports seeing one at a specific time/place.

- **Treat a user eyewitness report + app timestamp/location as an anchor,
  not a claim to defend against.** If the user says they saw it on a named
  camera, re-hunt that camera at that timestamp at full resolution before
  reporting absence. Cross-check: a detection-density peak in the same
  minute as the user's playhead is independent corroboration — say so.
  Never let a null from your own detector overrule the report without a
  stationary-target pass.
- **Movement-only filters miss feeding animals.** A mouse on a plate/wall
  edge has near-zero net displacement, so sustained-track/displacement
  thresholds return "0 tracks" while the animal is in frame. Always run
  the stationary pass (§5.3b) alongside the moving pass: blur, subtract a
  large-Gaussian local background (`frame − Gaussian(frame)`), threshold
  local darkness/brightness, take connected components in a plausible
  size band (~15–900 px at 4K for a distant mouse — recalibrate per
  camera/distance), and report presence/centroid per minute, not only
  tracks. Temporal-median background subtraction is self-defeating here:
  a stationary animal *becomes* the median background.
- **Behaviour test for a candidate blob:** track its centroid in a tight
  ROI over the full window and report median frame-to-frame step and
  spread. ~sub-pixel median step with a tight spread = fixed object;
  small jitter, occasional shifts, then a departure/appearance edge =
  animal-consistent. Compare time slices before/after any appearance or
  disappearance — that transition is often the only motion signal.
  Code pitfall: to find the darkest region use `dilate` then `minMaxLoc`
  (smallest window-max); `erode` finds the *brightest* patch and will
  confidently track the wrong thing.
- **Fisheye/360 cameras: tile by region and distrust raw counts.** Sensor
  shimmer, tree lights, and foliage can generate millions of small
  detections and even velocity-coherent chains — concentrated in one
  region. Velocity continuity alone does not certify an animal; check
  spatial distribution and concentration per tile before calling a track.
- **Vision verdicts on tiny IR blobs are unstable.** The same frame can
  return "no mouse" (plain) and "mouse at 0.82, 0.82" (contrast-boosted).
  Resolution is the binding constraint: a distant mouse may be only
  ~20–30 px in a 4K IR frame, below anatomy (ears/tail/snout) resolution,
  and the app screenshot the user sends is a downscaled panel (~500 px
  wide) that cannot be pixel-mapped onto the 4K source. Improve odds with
  a percentile stretch (1–99th or 2–98th) on the crop, then cross-check
  vision against the objective tracking numbers — never report a single
  vision_analyze verdict as settled.
- **Report certainty in tiers, honestly.** Separate (i) *location/object
  confirmed* (a small dark object exists at fraction/coords, detector
  peak corroborates the timestamp) from (ii) *species certified* (anatomy
  resolvable, or appearance/departure behaviour tracked). When (ii) is
  beyond the camera's resolution, say exactly that and hand the user
  evidence clips to judge with their own eyes — do not upgrade a guess
  into a finding, and do not downgrade a confirmed location into "nothing".
- **Evidence clips, not just stills:** deliver (a) a full-frame clip of the
  window and (b) a zoomed, contrast-boosted crop clip of the candidate
  region (ffmpeg `crop`+`scale`+`eq=contrast=…`, fps reduced), stored on
  NAS scratch. If the crop is not where the user is looking, ask for the
  nearest landmark (cord coil, shelving leg, wall corner) — descriptions
  map to the 4K frame when screenshot pixels cannot.
- **Physical follow-up:** a wall-hugging path along a baseboard/shelving
  edge is textbook run-along-the-wall behaviour — point at that edge/appliance
  gap as the entry-point candidate to seal/check.
