# Headless website review (no browser tool)

Use when reviewing a public page's UX/content/performance and no `browser_*` tools exist on this host. Pair with the `headless-chromium-render` skill for interpreter/executable pinning (probe interpreters for `playwright` + `greenlet`; pin the exact cached Chromium build with `executable_path=`).

## 1. Fetch raw first, then render

```bash
curl -sL "$URL" -H 'User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36' -o page_raw.html -w '%{http_code} %{size_download}\n'
```

Many pages ship content server-side. Render anyway for layout/screenshots — raw HTML alone cannot judge hierarchy, spacing, or responsive behavior.

## 2. Render + inventory in one Playwright pass

Render twice: desktop `1440x900` and mobile `390x844. For each, save full-page PNG, `document.body.innerText`, rendered HTML, and an inventory JSON:

- `title`, all `h1`/`h2`, all button labels
- all links as `text -> href` (catches wrong-domain `mailto:`, duplicate labels pointing to one destination, self-referential footer links)
- all `video[src,poster,aria-label,preload]` and `img[alt]` counts (missing alt = a11y finding)
- Performance: `performance.timing`, first-paint/FCP entries, summed JS/CSS/img/font bytes and resource count by type

Wait for client rendering to settle (`wait_for_timeout` plus, for live widgets, a second text/screenshot check) before judging skeleton/empty states.

## 3. Slice screenshots for vision analysis

Full-page captures are thousands of px tall and vision models downscale them into illegibility. Slice with ffmpeg into ~1500px-tall, half-width bands and analyze band-by-band (hero, mid sections, CTA/footer; mobile hero + video/card sections):

```bash
ffmpeg -y -i full.png -vf "crop=1440:1531:0:3062,scale=720:-1" slice3.png
```

Ask each vision call only about its slice: layout/alignment system, hierarchy, CTA prominence/conflicts, contrast, spacing, text density, tap targets (mobile). Treat vision output as hypotheses — verify every specific claim (numbers, labels, counts) against the inventory JSON/text from step 2 before putting it in the report.

## 4. Probe media cost separately

```bash
for v in video-slugs; do curl -sI "https://host/media/v1/$v.webm" | grep -i content-length; done
```

Report: per-video size, total media size, poster size, and the `preload` attribute. `preload="none"` means media is on-demand cost, not initial payload — say so. Check for format fallbacks (`<source>` elements / MP4) before claiming a browser cannot play the format, and confirm current support first.

## 5. Checks that repeatedly pay off

- Headline promises vs nav/CTA reality (e.g. "no signup" headline + prominent Sign up button)
- Same action, multiple labels ("Get started free" vs "Create a free workspace" vs "Sign up") — recommend one verb, specific to the product model
- Duration/title mismatches — verify against DOM text, never screenshot OCR alone
- Mobile nav: does the collapsed header still expose all primary destinations (hamburger), or only logo + one CTA?
- Video cards: controls visible in thumbnail state add noise; tiny UI text in posters is illegible at card size; duration placement/prominence
- Final CTA: risk-reversal microcopy ("no credit card", setup time), secondary-button boundary contrast, trust signals nearby
- Footer: column imbalance, duplicated legal links, self-referential column-header links, mixed taxonomies (function vs industry vs business model), status/company/social presence, wrong-domain contact links
- Theme toggle and icon-only controls: labeled for AT? tap target ≥44px on mobile?

## 6. Report shape

Prioritized Critical → Low. Per item: evidence (quoted label/value + where), what to change, why it matters (trust, conversion, accessibility, comprehension), concrete replacement. End with "what's working" so fixes don't regress strengths. Keep scope to the page reviewed; no unrelated findings, no invented timelines or metrics.
