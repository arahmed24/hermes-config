# Protect camera forensics: export, scan, track

## Where things live
- Recordings live on the **UNVR/NVR**, not on the Mac mini that views them. Check the NVR's
  Protect version, camera list, and each camera's recording mode (continuous vs event-only)
  and streams before pulling anything: continuous cameras have footage for any window;
  event-only cameras have gaps that scanning cannot recover.
- Each camera exposes a high-bitrate main stream (channel 0, e.g. 4K ~50 MB/min) and
  low-bitrate substreams (channel 1, e.g. ~1.6 MB/min). The substream is for *finding*;
  the main stream is for *confirming*. Order every job that way.

## API auth: two different doors
- **Stored API key → integration API only.** `/proxy/protect/integration/v1/...` lists
  cameras and serves snapshots. It **cannot export recorded video** — a 200 there proves
  nothing about video access.
- **Video export → private API with a UniFi OS session.** Log in for a session cookie,
  send the `TOKEN` cookie's value as the `X-CSRF-Token` header on every request, and call
  `/proxy/protect/api/video/export` with camera id, start/end (epoch ms), and channel.
  Missing/wrong CSRF header = silent failure even with a valid cookie.
- **429 = back off, don't retry-loop.** The export/recordings endpoints rate-limit fast.
  Space requests out; a 429 proves the endpoint exists and is the right door — it is not
  an auth failure.
- Keep credentials out of chat/logs; run fetch helpers via ssh on medusa
  (`ssh root@10.0.50.120`) and keep scratch under `/mnt/dockerdata/scratch/...` there and
  `/Volumes/arahmed/<job>-scratch/` here.

## Storage discipline (standing rule)
1. Announce the plan and footprint *before* fetching when the window is large: source NVR
   size/min, chosen stream, scratch location, and what gets deleted afterwards.
2. Process on medusa where possible; transfer only the working clip to NAS scratch.
3. Nothing large to the Mac mini's internal disk (`/System/Volumes/Data`) — verify free
   space before/after and report it.
4. Clean up intermediates (proxies, scans, temp frames, /tmp blobs on medusa) when done.
   Keep only: the master clip for the exact window *if* follow-up viewing is likely
   (offer deletion), contact-sheet evidence images, raw detection CSVs, and a FINDINGS.md.

## Finding the moment (cheap-first)
1. List Protect events for the window as a *hint only* — people/audio events mark busy
   periods; an empty event list does not clear the window.
2. Export the substream clip for a window bracketing the sighting (pad generously;
   sighting times from memory drift).
3. Run `scripts/motion_scan.py` (MOG2 background subtraction, small-contour centroids to
   CSV). Check the interpreter actually has OpenCV first — on this Mac `/usr/bin/python3`
   has cv2 while Homebrew python may not; verify with an import before launching a long scan.
4. Summarize detections per time bucket. Big frame-wide bursts = people or illumination
   changes (IR cut-over, lights); they mask small targets, so analyze quiet periods.
5. Pull main-stream 4K only for buckets with small-blob candidates, then re-scan those.

## Tracking: separate animal from flicker
- A real track has **net displacement over seconds**. Require centroid movement
  (e.g. >60 px at 1080p scan scale) across a sustained run; static clusters with constant
  centroids are flicker — blinking decorative lights through a window, reflections, IR
  noise — however many detections they produce.
- Filter by area band for the target size at scan resolution; huge areas are people/pets.
- Map scan coordinates to full-res explicitly (multiply by the scale factor) and state
  coordinates in the report, so a claim can be re-checked in the CSV.
- Verify entry/exit *regionally*: count detections in the floor band, counter band, and
  doorway separately for the window. "Came from the floor" requires floor-band detections
  *before* counter-band ones; zero floor movement across the window falsifies a climb
  story no matter what a single frame looks like.

## Vision-model pitfalls
- Do **not** ask a vision model to narrate dense multi-frame composites/contact sheets —
  it loops, misreads tiles, and invents paths. Show single frames or tight crops, and
  prefer deterministic detection output over its prose.
- Any vision claim about position must be cross-checked against detection coordinates
  (annotate detections onto a frame if needed). Unverified, it is a hallucination risk,
  especially for small dark objects in IR night footage.
- Contact sheets are good *evidence displays* once detection has localized the subject;
  they are bad *discovery* tools.

## Cross-camera checks
- Check adjacent cameras for the same window (hallway, living-room 360, relocated
  cameras) — the subject's origin/exit may only be visible there.
- Confirm each camera's *physical* location from a live snapshot taken now; a camera
  labelled for one room may have been moved, and its older footage belongs to the old room.
- Report negative cross-checks explicitly ("no track in hallway/Living 360 footage") —
  they bound where the subject was *not*, which constrains the entry route.

## Commissioning a new/moved camera (verification details)

Endpoints that worked against this NVR (private API, UniFi OS session + `X-CSRF-Token` from the `TOKEN` cookie):
- `POST /api/auth/login` — session cookie; take the `TOKEN` cookie value as the CSRF header.
- `GET /proxy/protect/api/cameras` — full camera list; match by `name`, read `type`/`model` to identify the ecosystem before asking for any third-party login.
- `GET /proxy/protect/api/cameras/{id}` — single-camera detail (same fields, fresher).
- `GET /proxy/protect/api/events?camera={id}&start={epoch_ms}&limit=N` — post-adoption proof. Expect `deviceAdopted` / `cameraConnected` at adoption; a brief `disconnect`+reconnect during setup is normal. `smartDetectZone` / `smartAudioDetect` after adoption = detection actually firing.
- `GET /proxy/protect/api/nvr` — NVR identity/version sanity check.

Fields to read on each camera (don't guess from the UI):
- Life: `state` (`CONNECTED`), `isRecording`, `hasRecordingStarted`, `hasRecordings`, `isRecordingsPaused`, `lastMotion` (epoch ms → local time).
- Recording: `recordingSettings.mode` (`always` vs event/schedule), `recordAudio`, `recordVideo`, `recordingSchedulesV2`; `currentResolution`; `recordingPath`.
- Detection: `smartDetectSettings.objectTypes` / `audioTypes`, `motionZones` (full-frame default = unrestricted).
- Firmware: `firmwareVersion` vs latest in the `deviceUpdatable` event metadata (`latestFirmwareVersion`). An update POST that 403s is a hard stop — route the user to the Protect UI instead of trying more guessed paths.

Non-endpoints (404 here — do not re-probe): `/recordings`, `/consoles`, `/storagespaces`, `/retentions`, `/storages` under `/proxy/protect/api/`. Recording/retention proof comes from the camera flags and events above; per-camera retention fields are often null because retention is NVR-wide.

Visual check: pull a current snapshot and have it described frame-by-frame. The private API snapshot endpoint `GET /proxy/protect/api/cameras/{id}/snapshot?t={epoch_ms}` works with the same UniFi OS session; the integration API also serves snapshots (see API auth above). Judge against the *intended* coverage, not mere sharpness: framing (which wall/room), height (sitting on a counter vs mounted), foreground obstruction, and glare off bright surfaces. Report adoption/config state and physical-view findings separately — a camera can pass the first and fail the second.

Third-party cameras adopted into Protect (e.g. Tapo models): expect a thinner feature set — `smartDetectSettings.objectTypes` may be empty (recording only, no server-side smart alerts) and the snapshot endpoint may return HTTP 500 even while the camera is CONNECTED and recording. Report those as integration limits; do not infer the camera is offline, and do not assign it an alerting role it cannot fill. For recurring animal detection on surfaces, see `references/mouse-counter-watch.md`.

## Report shape
- Source camera(s), stream/channel, window, and where footage was processed/stored.
- Timestamped timeline from detections (coordinates + areas), with flicker/burst noise
  called out separately from the real track.
- Entry/exit conclusion graded by evidence: proven by regional detection counts vs
  inferred. Say plainly when the observed window starts *after* entry (subject already
  on the surface) — that itself points the follow-up under/behind furniture.
- Storage outcome: sizes pulled, kept, deleted; Mac mini internal disk untouched.
- Concrete next physical check (e.g. inspect the gap the subject exited through).
