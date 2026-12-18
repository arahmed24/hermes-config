---
name: shareable-image-meme
description: "Make memes/images to send in chat via HTML + Chromium."
version: 1.0.0
metadata:
  hermes:
    tags: [meme, image, graphic, visual, chrome, telegram, whatsapp]
---

# Shareable Image / Meme via HTML → Chromium

Produce a **static image** (meme, card, visual, infographic) to send in chat when no image-gen API is wired. Build it as HTML+SVG, screenshot it with the cached headless Chromium, verify with vision, deliver as a PNG. (Distinct from single-file-html-app, which builds a *working interactive* app; here the deliverable is a picture, not an app.)

## Pipeline
1. **Build the graphic as one HTML file** with a fixed pixel canvas (e.g. 1080×1080 square or 1080×1350 portrait). Use absolute-positioned `.panel` divs per strip/panel; draw any figures in **SVG** (crisp, scriptable); style meme captions as bold text with a black outline — `color:#fff; -webkit-text-stroke:5px #000; text-shadow:4px 4px 0 #000` — so it reads over any background. Keep text to 1–3 short punchy lines; do the storytelling in the panels. Write with `write_file`.
2. **Screenshot with the CACHED Playwright Chromium** (there is no Hermes browser tool on this host). Pin `executable_path` to the exact build on disk — `ls ~/Library/Caches/ms-playwright/` → use `chromium_headless_shell-<N>/chrome-headless-shell-mac-arm64/chrome-headless-shell` (NOT whatever a fresh `pip install` wants). In the script: `launch(executable_path=EXEC, headless=True)`, `new_context(viewport={w,h}, device_scale_factor=2)` for crisp 2× output, `page.goto('file:///abs/path.html')`, `page.screenshot(path=..., full_page=False)`. Write the script to `/tmp/*.py`, don't inline it. (Same executable-pin pattern as the headless-chromium-render skill, but pointing at a local `file://`, not fetching remote.)
3. **Verify with vision_analyze before sending.** It **times out on large 2× images** (2160+ px). On timeout, **crop the PNG into bands/sub-regions with PIL** (`im.crop(...)` per panel, downscale) and verify each crop — that's what actually gets read. Check: every line legible, no text clipped at panel edges, no caption overlapping a figure, each panel shows what you intended. Fix the HTML and re-screenshot until clean.
4. **Deliver** the final PNG with `MEDIA:/abs/path/to/file.png` (Telegram/WhatsApp send it natively).

## Craft — what makes it actually funny (the user rejected a "PSA" version as not funny)
- **The joke is the structure, not the stated moral.** A meme that spells out the lesson ("learned your lesson, stop smoking") reads as a public-service ad and gets called out as unfunny. Put the **reversal/exaggeration in the pictures**: an absurd before/after (over-the-top smug → humiliated payoff), visual escalation, and a punchline caption that *implies* the moral instead of announcing it.
- **Lean into the user's voice:** rickshaw/Urdu/Hinglish humor, playful third-person. Exaggerate the character and the stakes; don't narrate the point. Let the gap between panel 1 and panel 2 be the punchline.
- If a version comes back "doesn't seem funny," rebuild the *gag* (escalation + twist), not the same idea with better words.
