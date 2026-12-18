---
name: funny-image-meme
description: "Use when making an image meme: HTML/SVG, Chromium, Hinglish."
version: 1.0.0
metadata:
  hermes:
    tags: [meme, image, html-svg, humor, hinglish]
---

# Funny Image Memes (HTML/SVG -> headless Chromium -> vision-verified PNG)

## Hard rules for THIS user (apply to every meme)

- **The joke must land visually, not in the caption.** A meme that states its own moral ("lesson learned, don't smoke") reads as a PSA and gets rejected — Asif bounced exactly that draft ("doesn't seem funny"). Structure a real reversal: the character's action contradicts his words, he becomes the thing he mocked (the smug smoker becomes the nagging one), or the signature object is visibly dead (unlit cigar, empty glass). Caption sets up; picture delivers.
- **Hinglish/Urdu voice, playful and roasty** — "BROTHER" as the address, skull/🚭 emoji as punctuation. Keep his tone: self-deprecating, rickshaw-art energy, not clean corporate.
- **Deliver the PNG via MEDIA: on Telegram.** Don't stop at a description or an HTML file.

## Workflow

1. **Single-file HTML, 1080x1080 page**, with one or two SVG panels (flat cartoon style: circle heads, thick `stroke-linecap=round` features, solid fills, no gradients). Reusable parts (cigars, smoke) go in `<defs>` + `<use>`.
   - Meme text overlay: `.t { position:absolute; font-weight:900; color:#fff; -webkit-text-stroke:5px #000; text-shadow:4px 4px 0 #000; }`, centered, all-caps.
2. **Render** with the cached Playwright headless shell (see the `headless-chromium-render` skill for the `executable_path=` pattern and the heredoc-guard rule — non-trivial scripts go through `write_file` to /tmp, never `python3 - <<EOF`):
   ```python
   ctx = await b.new_context(viewport={"width":1080,"height":1080}, device_scale_factor=2)
   await p.goto("file:///tmp/meme.html", wait_until="networkidle")
   await p.screenshot(path="/tmp/out.png")
   ```
3. **Verify with vision_analyze, then patch and re-render** until clean. Expect at least 2 iterations: the first render almost always has clipping or overflow.

## Pitfalls (cost time, hit in the wild)

- **Text in a panel is positioned relative to the PANEL, not the page.** A `.t { top: 752px }` inside a panel at `top:720` silently lands 32px below the page bottom — the panel renders blank and you only find it when you crop and check each band separately. Position overlay text in panel-local coordinates.
- **vision_analyze TIMES OUT on 2160x2160 (2x-scale) screenshots.** Before analyzing, downscale with PIL to ~900–1200px or crop the region of interest (a specific panel, a speech bubble). Retry on timeout is fine, but downscaling makes it reliable.
- **Multi-line text in a speech bubble overflows the rounded rect.** Size the bubble for the longest line: widen the box and shrink the font, then verify with a cropped vision pass. Check that the tail points at the actual speaker.
- **Never leave placeholder glyphs in rendered text.** Wrote `(skull)` and `(no-smoking)` as stand-ins and had to patch — use real Unicode emoji (💀 🚭) in the HTML text nodes; Chromium renders them fine. Literal-preservation: if the user gave a word/phrase, keep it verbatim in the final render.
- **Headline vs. bubble overlap:** top headline band eats the first line of a bubble placed too high. Keep the bubble below the headline band; verify by cropping the bubble region.

## Quality bar before sending

- Every text line fully inside the frame, no letter clipped by borders (crop the edges to check).
- The punchline is readable in under 5 seconds: setup line on top, visual reversal below, one emoji as the final beat.
- If it can be summarized as a health-education poster, it's not done — make the character do the funny thing instead.
