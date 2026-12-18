# Pencil-on-Paper Style (hand-drawn UI mockups)

Use when the user asks for a "pencil" / "hand-drawn" / "sketch" look, or for any
Control Tower screen. User taste: hand-drawn register for personal tools; flat
consumer-gadget looks (loud primaries, corporate grey panels, clip-art,
ePaper/smart-display UIs) are explicitly rejected — do not default to them for his projects.

## Tokens
- **Paper**: `#f8f4ea` warm off-white + grain via `body::before` with a data-URI SVG
  (`feTurbulence` baseFrequency ≈0.9, `stitchTiles`, `feColorMatrix` → warm grey
  at low alpha ≈0.04–0.05; layer opacity ≈0.55).
- **Ink**: graphite `#3d3a36`; muted `#6e6a63`. Never pure black.
- **Accents** (muted "colored pencil", used sparingly — status lamps and names only):
  green `#4a8f5c` · amber `#c2892b` · red `#b0524a` · blue `#4a6fa5`.
- **Type** (Google Fonts, keep to these two): **Caveat** (headings, annotations;
  weights 500–700) + **Patrick Hand** (body). `cursive` fallback. CDN loads fine
  in headless Chromium (check `document.fonts` status after load).
- **Hand-drawn sparkline**: SVG path with jittered control points in the accent
  ink, plus a dashed `#6e6a63` baseline. Reads as pencil; don't use smooth beziers.

## Hand-drawn construction
- **Wobbly borders**: 2.5px solid ink with asymmetric `border-radius`; rotate
  variants so no two boxes match:
  `255px 15px 225px 15px/15px 225px 15px 255px` ·
  `15px 225px 15px 255px/255px 15px 225px 15px` ·
  `225px 15px 255px 15px/15px 255px 15px 225px`.
  Scale values down (10–26px) for pills/buttons.
- **Lamps/dots = pencil hatching**:
  `repeating-linear-gradient(45deg, <accent@.55–.65 alpha> 0 2px, transparent 2px 6px), <accent@.12>`
  + wobbly radius `48% 52% 45% 55%/55% 45% 52% 48%`.
- **Placement**: rotate panels/phones/cards ±0.4–0.5° (alternate direction).
  Dividers: 2px solid `rgba(61,58,54,.25–.28)`, rotated -0.2°.
- **Arrows**: inline SVG — one gentle cubic bend + two short strokes as the
  arrowhead; 2.4px, round caps, ink color.
- **Annotations**: Caveat, muted ink, floating in the margins with an arrow into
  the target; 2–4 short lines, lead word bold. A wavy-strikethrough path under a
  rejected alternative is a good author's-note touch.

## QA pitfalls (each cost real time on v1)
- **vision_analyze times out on large PNGs** — paper grain defeats compression and
  >~1.5MB fails the vision endpoint. Fix: `sips -Z 1600 in.png --out sm.png`, then
  `sips -s format jpeg -s formatOptions 75 sm.png --out qa.jpg` (→ ~200KB), retry.
  Ship the full-res PNG to the user; only the QA copy is downscaled.
- **Verify overflow programmatically, not just by eye** (the vision endpoint is
  flaky): compare `getBoundingClientRect()` per element against the canvas. For
  text-vs-sibling overlap, measure with a `document.createRange()` over the text
  node — NOT a cloned block element: a static block's box spans its containing
  block and lies about the text width (false positive).
- **Absolute annotation containers**: an `position:absolute` container holding
  inline text plus a right-anchored child auto-sizes to the inline text, so the
  child's `right:0` lands *inside* the canvas → mid-row collision. Give the
  container explicit `left` **and** `right`, then anchor the child `right:0`.
- **Fixed-size mockup canvases**: `html,body{width:Wpx;height:Hpx;overflow:hidden}`;
  screenshot with the exact clip; assert no element exceeds the canvas bounds.

## Control Tower project state
Spec: `~/Documents/control-tower-spec.md` · running log: `~/Documents/control-tower-notes.md`
· mockup v1: `~/Documents/control-tower/mockup-v1.png` (source HTML in the same
folder). The user wants the notes log updated as the design evolves — append there
every time the look or structure changes.
