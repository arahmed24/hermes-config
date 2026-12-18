---
name: "meme-making"
description: "Use when Asif wants a meme: twist in the art, not PSA text."
version: 1.0.0
author: agent
metadata:
  hermes:
    tags: [creative, meme, html, chromium, hinglish]
    related_skills: [headless-chromium-render]
---

# Meme making for Asif

He asks for memes with Hinglish/Urdu premises (often a character arc: a guy who "kabhi sabak na seekha" finally learns his lesson). Deliver as 1–3 panel cartoons, one PNG, sent via MEDIA:.

## The funny bar (learned from a correction — read first)
A PSA is not a meme. A first pass that explains the moral in captions and draws polite characters reads as a health-education poster — the user's verdict is "doesn't seem funny."
- The joke must live in the **image**: visual exaggeration (character *drenched* in cigars, not holding one) and a **twist** on the expected outcome (the victim becomes the exact nag he used to mock; the dead cigar held like a funeral bouquet). Captions are tags, not morals.
- If the caption alone could stand as a wellness poster, it's not funny yet — add a visual punchline before delivering.
- Faces: exaggerated (huge grin, half-lidded smug eyes, tears streaming, doctor with hands up in shock). Never serene.
- Voice: colloquial Hinglish ("sab theke hai", "feral jaye"), not textbook Hindi. Keep the user's own phrasing verbatim when he supplies a line.
- 2–3 panel arc works: setup (peak smugness, maximum exaggeration) → consequence (visibly obvious, e.g. hospital) → twist line (the reversal that lands the joke).

## Pipeline (proven)
1. **Write one HTML file**: 1080×1080 canvas; flat SVG characters (simple circles/paths — keep geometry consistent across panels, only state changes: expression, props, setting); meme text in `Arial Black` 900, white fill, `-webkit-text-stroke: 5px #000` + `text-shadow: 4px 4px 0 #000`; speech bubbles as white rounded rects with 5px black borders.
2. **Render** with headless Chromium — see `headless-chromium-render` for the executable-pinning pattern (fresh pip playwright pins a wrong browser build; always pass `executable_path=`). Use `device_scale_factor=2` so stroked text is crisp in the 2160px output.
3. **Verify with vision before sending**: crop panel/bubble regions with PIL and downscale to ≤1000px, then vision_analyze the crops (full-retina 2160px images time out vision flakily; 700px crops read instantly and reveal clipping). Check: text legible, nothing clipped at panel edges, bubble text inside its border, the punchline is visually readable (a "dead" cigar must look dead — remove the smoke wisp).
4. **Deliver** with `MEDIA:/absolute/path.png` and offer one escalation variant (harsher roast / extra panel) — he tends to want it.

## Pitfalls
- Absolute-positioned captions inside a panel are **panel-relative**: `top:752px` in a 360px-tall panel = a silent blank band. The vision check is what catches it.
- Keep speech-bubble text narrower than the bubble box or letters cross the border — long second lines are the usual offender; widen the box or shrink the font, then verify with a crop.
- Long Hinglish lines overflow the 1080px width — split into two `<text>` lines.
- Keep one consistent character across panels (same head/shoulder geometry); only swap face, props, and setting, or it won't read as "the same guy who got his lesson."
- vision_analyze timeout: retry once; if persistent, shrink the image (crop/downscale) rather than re-rendering.
