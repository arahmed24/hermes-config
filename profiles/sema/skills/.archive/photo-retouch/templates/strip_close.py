#!/usr/bin/env python3
"""Close the gap between two subjects: remove full-height vertical strips of
plain background and join the sides; optionally take the remaining closure as
a uniform right-edge crop (all rows lose the same original-x range).

Known-good shape from a real group-photo edit (verified clean at 2x zoom).
Copy, set the PARAMETERS, run. All coordinates are original-image pixels.

  kept region = [0, s0) + [s0+w0, s1) + [s1+w1, w - CROP_RIGHT)
                (one term per strip, plus the final segment)

ARITHMETIC — read before editing any slice: a segment that starts at a strip's
LEFT edge instead of at the previous segment's end pastes the "removed"
region back in, and row[:W] then silently crops a different side of the image
than intended. Keep strip widths constant across all rows and the crop
uniform; the asserts and the printed table below exist to make violations loud.

Rules: strips only in plain background (never inside a silhouette); route
strip edges between window mullions; check the crop zone for anything
important (prop, handle, half a face) before taking a right-edge crop.
"""
from PIL import Image
import numpy as np

# ----------------- PARAMETERS (measured from one real photo — re-measure) ---
SRC = "original.jpg"
OUT = "edited.jpg"
# (left, width): full-height strips, in left-to-right order
STRIPS = [(632, 55), (700, 25)]
CROP_RIGHT = 0          # extra uniform right-edge crop, all rows (px)
# ---------------------------------------------------------------------------

im = Image.open(SRC).convert("RGB")
a = np.asarray(im, dtype=np.float32)
h, w, _ = a.shape
total_removed = sum(ww for _, ww in STRIPS) + CROP_RIGHT
W = w - total_removed
assert W > 0 and (STRIPS or CROP_RIGHT > 0), "nothing to remove"
for i, (l, ww) in enumerate(STRIPS):
    assert l + ww <= w, f"strip {i} runs off the image"
    if i > 0:
        assert l >= STRIPS[i - 1][0] + STRIPS[i - 1][1], "strips overlap or out of order"

# kept segments as (start, end) original-x ranges
segs = []
prev = 0
for (l, ww) in STRIPS:
    segs.append((prev, l))          # kept, up to this strip's start
    prev = l + ww                   # skip the removed strip
segs.append((prev, w - CROP_RIGHT)) # final kept segment (right-edge crop)

out = np.zeros((h, W, 3), dtype=np.float32)
for y in range(h):
    # (n,3) row arrays: concatenate along axis 0 — hstack would join channels
    row = np.concatenate([a[y, s:e] for s, e in segs], axis=0)
    assert len(row) == W, f"row {y}: {len(row)} != {W} — segment math wrong"
    out[y] = row

# 1px lerp seam blend at each segment boundary (no wide Gaussian)
boundaries = []
acc = 0
for s, e in segs[:-1]:
    acc += (e - s)
    boundaries.append(acc)  # final x where the next segment starts
blend = np.asarray(out, dtype=np.float32).copy()
for y in range(h):
    for fx in boundaries:
        if 0 < fx < W - 1:
            blend[y, fx] = 0.5 * blend[y, fx - 1] + 0.5 * blend[y, fx + 1]

Image.fromarray(blend.astype(np.uint8)).save(OUT, quality=93)

# ---- VERIFICATION: read this before trusting the result ----
print(f"saved {OUT} ({W}x{h})")
for i, (l, ww) in enumerate(STRIPS):
    print(f"  strip {i}: removed orig x[{l}, {l + ww})  (width {ww})")
if CROP_RIGHT:
    print(f"  crop: every row loses orig x[{w - CROP_RIGHT}, {w})")
else:
    print("  right edge: untouched (original right edge kept)")
print("  seam final-x positions:", boundaries)
