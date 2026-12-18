# Pulling recorded footage from UniFi Protect, and offline motion analysis

## Video export (the path that works)
The stored API key only works on the newer integration API, which has `cameras` and
`cameras/{id}/snapshot` but **no video**. Recorded video needs a UniFi OS *session*:

1. `POST https://<nvr>/api/auth/login` with `{"username":...,"password":...}` -> sets a
   `TOKEN` cookie (HTTP 200).
2. Send that cookie **plus** `X-CSRF-Token: <TOKEN value>` and
   `GET /proxy/protect/api/video/export?camera=<id>&start=<ms>&end=<ms>&channel=<n>`.
   Missing the CSRF header => 403. `POST /export` => 403. `/api/recordings`, `/api/v5/*` => 404.
   Timestamps are **epoch milliseconds, UTC**.
3. Rate limits are real — space out probes or you get 429.

`GET /proxy/protect/api/events?start=&end=&camera=` (same session) gives motion/smart-detect
events; useful to rule a window in or out, but small animals fall below its thresholds entirely.

### Channel economics (G6 Instant, 4K model)
Always-on recording writes every enabled channel: ch0 4K/16 Mbps ~50 MB/min, ch1 720p,
ch2 360p ~1.6 MB/min (12-13x cheaper). Export any single channel on demand — so keep the
camera on 4K for evidence and pull 360p for wide scans, 4K only for the active window.
Check `channels[]` in `GET /proxy/protect/api/cameras/{id}` for width/height/fps and whether a
channel is even enabled before assuming a resolution problem — the camera may be 4K while the
2nd/3rd channels are disabled entirely.

## Offline motion detection that actually finds a mouse
Protect will not detect a mouse; scan the raw frames instead.

- Downscale a 4K master to 1080p for the **detection pass** only (CPU), then verify every hit
  against the true 4K frames before claiming anything.
- MOG2 background subtraction + area gating (roughly 5-600 px at 1080p) works.
- Do **not** filter on net displacement alone. A mouse feeding/stationary on a plate is a persistent
  small blob at a fixed x/y for minutes, and a "must move >=25px" filter silently discards exactly
  the best evidence. Keep both classes as candidates: (a) blobs that walk a consistent path, and
  (b) small persistent blobs at a stable, non-specular spot. Disambiguate by eye at 4K, not by threshold.
- Never report "0 tracks" as a negative without naming the filter that produced it. A camera whose
  scan says zero can still have captured the animal; the filter, not the camera, is the usual culprit.
- Require **net displacement and straightness**, not just "activity": lights through a window and
  shimmering foliage generate thousands of coherent-looking short chains. A real animal shows a
  handful of chains over minutes, in a localized region.
- Separately test the **floor band** (e.g. y>700 at 1080p) when the question is "did it climb up?"
  A zero count there is a strong, useful negative.
- Reporting times: convert clip-relative seconds to wall clock by adding the clip start, and
  state the timezone.

## Household gotcha
A camera's Protect label can be stale — a unit physically relocated to another room keeps its
old name (e.g. "Mud Room Hallway" filming the kitchen). Confirm with a live snapshot before
reasoning about what a camera could or couldn't have seen.

## Fisheye / 360 ceiling cameras (G6 Pro 360, 3504x3504)
They cannot resolve a mouse: at ceiling distance the animal is a few pixels and sits below the
sensor's shimmer floor. A tile-based scan on such a frame returns millions of detections that no
straightness/velocity filter can separate. Say so plainly instead of reporting a filtered-out
non-result as if it were evidence.
