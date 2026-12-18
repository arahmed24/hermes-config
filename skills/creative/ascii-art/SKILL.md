---
name: ascii-art
description: "Use when drawing a picture with ASCII characters."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [ascii, text-art, terminal-art, drawing]
    related_skills: [ascii-video]
---

# ASCII Art (static drawings)

Hand-drawing a picture out of monospace characters. For converting video/audio into ASCII *animation*, use `ascii-video` instead.

## When to use

"Draw me a X using only ASCII characters", terminal art, text-art logo, a shape to paste into chat or a code comment.

## The rule that matters

**Silhouette first, symmetry last.** ASCII drawings fail in one of two ways: the character budget is too small for the shape to emerge, or the shape is built symmetry-first so it reads as a generic blob. A banana, a fish, a shoe — every recognizable object has an *asymmetric outline that converges at two points*. Build that outline, then add interior detail.

## Procedure

1. **Fix the grid size.** Choose rows first. Detail below ~10 rows reads as noise; above ~24 rows the shape drifts when chat wraps. Typical chat drawing: 14–20 rows.
2. **Convert proportions.** Monospace cells are about twice as tall as they are wide, so columns ≈ 2 × (width ÷ height of the real object) × rows. A wide object needs a proportionally wider grid; ignoring this is what makes horizontal objects look squashed.
3. **Sketch the outline in your head as two arcs.** Outer edge and inner edge, meeting at both ends. For a crescent: one long convex sweep, one shallower concave return.
4. **Place guide characters, not details.** `/ \ | ( ) _ -` carry curvature; `█ # @` carry weight/terminators; `. , '` carry texture. Put the two ends down first, then connect them.
5. **Add interior only after the outline reads.** Spots, shine, seams — a few marks, spaced unevenly. Filling the interior flattens it.
6. **Verify before sending.** Read the draft as a silhouette: does it look like the object at arm's length? Count characters per line — ragged widths destroy the shape once the block is centered.
7. **Deliver in a fenced code block** so monospace alignment survives chat rendering.

## When a reference image is supplied

Do not freehand from memory of what the object "is". Extract structure from the image with `vision_analyze`, asking for **character-level structure, not description**: where the stem sits, which character forms the outer edge, where the two edges converge, which glyph marks the tip. Then rebuild that skeleton in your own grid. Descriptions ("a curved yellow banana") reproduce the *idea*; character placement reproduces the *drawing*.

## Pitfalls

- **The apple/orange trap.** A closed rounded dome, symmetric about a vertical axis, is an apple. Cream the shape by tapering both ends and offsetting the two arcs — a closed symmetric blob never becomes a banana no matter how many spots you add.
- **Redrawing details when the silhouette is wrong.** If the outline is wrong, added detail cannot rescue it. Go back to step 3 and move the endpoints.
- **Apologising instead of redrawing.** Replies that narrate defeat ("I give up", "you win", "ASCII can't do curves") read as not trying, and the user who says "try harder" is asking for a different *approach*, not contrition. Say nothing about the difficulty; redraw the silhouette with a changed strategy.
- **Blind iteration.** More than two attempts with no structural change is a loop. Change the method — new grid size, new endpoints, or extract structure from a reference — not the punctuation.
- **Smart quotes and tabs.** Curly quotes and tab stops break alignment; use plain ASCII spaces and straight glyphs only.

## Quick sanity check

```
 ██--.-----
 /  .     /
/  .     /
|  .     |
 \ .     |
  \     /
   \   /
    \\ /
      \
```

One edge is near-vertical, the other sweeps; the ends taper; the interior has three marks. That asymmetry is the whole trick.
