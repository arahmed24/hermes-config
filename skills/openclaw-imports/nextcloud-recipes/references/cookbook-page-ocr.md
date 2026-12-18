# Transcribing physical cookbook pages (local OCR)

Use when a recipe arrives as a photo of a printed cookbook page and `vision_analyze` times out (it does so repeatedly on full-page phone photos — two failed attempts is the cutoff; don't keep re-polling it). Local tesseract (`/opt/homebrew/bin/tesseract`) handles these reliably.

## Ladder
1. `sips -g pixelWidth -g pixelHeight <jpg>` — spreads are usually portrait (e.g. 720x1280) with the book rotated 90° in frame, the two pages stacked vertically.
2. Rotate BOTH ways with PIL (`im.rotate(90, expand=True)` and `im.rotate(-90, expand=True)`), upscale 1.5× LANCZOS, run `tesseract <img> <out> --psm 3` on each. The correct orientation returns clean text; the wrong one returns 0 lines or mirrored garbage. A full-page photo may be small enough to skip upscaling, but the recipe-column text is usually too small — 1.5–2× helps.
3. For ambiguous tokens (fractions, tiny quantities): crop just the relevant column (page columns split at roughly x≈50% of the width), re-upscale 2.5×, run with `--psm 6` (single uniform block). A full-page `--psm 4` returns nothing on rotated/curved pages — don't use it.
4. Cross-check the transcript against the message's own vision summary and a second tighter crop of any line you doubt before finalizing.

## Misreads seen on cookbook print (fix by pattern, not by re-OCR)
- ½ → `%` or `\` ("1/2 tablespoon" came back as `% tablespoon` and `\ tablespoon` in the same run)
- `handful` → `hondful`; `grated` → `gariic`; `black` → `block`; `caramelized` → `coromelized`; `Mediterranean` → `Mediterraneon`
- `g` (grams) → `9` ("500 g" → "500 9"); `1 lb` → `1 !b`
- A quantity can vanish entirely (e.g. "olive oil" with no measure). If the source prints no quantity, keep the line unitless — do NOT invent a measurement.

## Save conventions for these recipes
- Description source line: `family cookbook, <section> (p. <page>)` — no `url` field.
- If the book prints no prep/cook/total times, leave all three unset (the API accepts their absence); estimating durations misrepresents the source.
- A user photo of himself cooking the dish is the hero image (see SKILL.md Conventions), not the book's own photo.
