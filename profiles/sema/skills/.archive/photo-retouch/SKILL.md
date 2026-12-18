---
name: photo-retouch
description: "Use PIL for photo retouches: composites, crops, seam checks."
---

# Photo Retouch (PIL, no generative AI)

Best-effort photo editing with PIL + numpy: moving subjects, closing gaps, cropping, levels. For this user a group/social photo edit is a real deliverable: do it, verify it, and state the limits honestly.

## Capability boundary (state it in one line)
- PIL can: crop/resize, levels, rotate, rigid subject moves, strip-removal composites, mirror fills.
- PIL cannot: drape a new arm over a shoulder, bend a pose, add an object that isn't in frame. If the ask needs generated pixels: say so in one line, deliver the closest PIL-achievable version (e.g. close the spacing so the person reads as part of the group), and offer the generative alternative (the user's Photoshop/Canva with the exact prompt, or an image-edit API key). Never silently downgrade the ask.

## 1. Diagnose before cutting
1. Vision on the full image first, then re-confirm every pose/edge claim on a full-resolution crop — small overviews (<=480px wide) hallucinate detail (e.g. a phantom "arm-over-shoulder" chain that full-res shows as arms down). Base what you tell the user on full-res only.
2. In this deployment vision times out on tall/narrow crops — use squarish crops (~300x330 works; 200x880 timed out), or measure numerically instead.
3. When vision is ambiguous or self-contradictory, take numeric ground truth in numpy: per-column brightness profiles across a band, local-contrast peaks (mullions, edges), seam-mismatch energy (step 2).
4. Build a short table of x/y ranges for every subject edge and every background feature the cut could cross, BEFORE cutting. Cut from the table, not from descriptions.

## 2. Strip removal (closing a gap between two subjects)
The reliable non-generative way to pull a person closer: remove one or two vertical strips of plain background between them and join the sides. `templates/strip_close.py` is the known-good implementation — copy it, set the parameters.
- Keep every strip in plain background (dark wall / window glass); never inside a subject silhouette.
- Route strip edges to land BETWEEN window mullions: a mullion fully inside a strip is cleanly removable (the window just reads as one narrower pane), but a strip edge half-cutting a mullion is a visible step.
- Pick each strip's x by minimizing seam-mismatch energy: for candidate left edge A and width N, sum |I(A-1,y) - I(A+N,y)| over y — do it per 64-row band, pick the min-energy A per band, then smooth. Full-height constant strips keep the right edge of the image untouched; that is the safe default.
- If the plain gap is smaller than the needed closure, take the remainder as a UNIFORM right-edge crop (all rows lose the same original-x range — no per-row edge change). Check the crop zone for anything important (prop, handle, half a face) first; if something important sits there, reduce the closure to what the plain gap allows instead.
- Tapered (ramped) strips — width growing over ~30-75 rows — are the risky advanced option: any per-row width change re-crops the image edge per row, so the ramp must sit where the affected edge is plain background, or the edge content steps at the change rows. Prefer constant strips + uniform crop; use a ramp only when the plain zone allows it.

## 3. Seam treatment
- Blend each seam with a 1px lerp (average the seam column with its two neighbors). NOT a wide Gaussian: 3px+ blur smears horizontal reference lines (window sill, wall/floor line) into visible kinks.
- A 2-3 row crossfade is fine where a ramp meets unchanged region; never crossfade over a face or bright feature.

## 4. Verify before delivering (non-negotiable)
1. **Arithmetic, not eyes**: print the per-row kept spans and the final-x -> original-x mapping of the image's right edge (`strip_close.py` does this with asserts + a regime table). A segment that starts at a strip's LEFT edge instead of the previous segment's end silently pastes the "removed" region back in, and `row[:W]` then crops a different side of the image than intended — a vision check cannot catch an edit that did the wrong thing well. Read the printed table and confirm nothing important is in any dropped zone.
2. **2x-zoom forensic crop** (LANCZOS) of every join zone -> vision: "seam line? broken light dots? kinked horizontal? smeared body edge?"
3. **Full-image preview** for composition and how the gap reads.
4. Expect a v1 -> v2 loop (straight cut -> feature-routed strips). Iterate on any flagged artifact and re-verify after each change.

## 5. Deliver
Send the file, then state plainly: what moved (gap X->Y px, width A->B), that it was verified clean at 2x, and what it can't do (pose changes). Encrypt original + output per the standing rule (secure-doc-processing) — an edited photo is a derivative of a sensitive upload.
