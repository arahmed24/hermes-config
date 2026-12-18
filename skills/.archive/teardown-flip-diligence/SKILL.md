---
name: teardown-flip-diligence
description: "Use when evaluating a teardown, rebuild, or house flip."
version: 1.2.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [Real-estate, Teardown, Flip, NJ]
    related_skills: [grounded-citations, blocked-page-recovery]
---

# Teardown / Flip Diligence

Class: feasibility + P&L analysis of a teardown/rebuild or a flip. The user's
first project is 140 Harrow Rd, Westfield — parcel facts, the RS-8 zoning
envelope, and a dated market baseline live in `references/westfield-baseline.md`
(as of 2026-09-15). Treat that file as a baseline, not gospel: re-verify
anything money-critical live before quoting it.

## Workflow

1. **Establish the parcel from the user's documents** — survey (legal
description with courses/dimensions), SDL printout, tax bill, tax map.
   - `pypdf` `extract_text()` works on government PDFs with text layers (title
     letters, tax bills). Scanned pages return empty — render with pymupdf:
     `import pymupdf` (the `fitz` alias is deprecated) and
     `pymupdf.open(pdf)[i].get_pixmap(matrix=pymupdf.Matrix(3,3))` → PNG →
     `sips -Z 1400` to downscale → vision_analyze. pymupdf is not preinstalled
     in the Hermes helper venv: `uv pip install -p
     ~/.hermes/hermes-agent/.venv-uv/bin/python pymupdf` (a bare `uv pip
     install` lands where `uv run` can't see it, and `sips` alone renders PDFs
     at only 72dpi — too small for fine print). Oversized full-page pixmaps can
     fail the PNG writer; a 2–4x matrix plus a PIL crop of the region of
     interest is the working combo.
   - Cross-check the same facts across at least three sources: block/lot,
     dimensions, last sale, assessment, owner name. Mismatches mean a stale or
     wrong document.
   - Read the assessed land/improvements split: if land is ~90%+ of the
     assessment, the structure is not the value — that is the teardown thesis.
     Building class codes (e.g. `1.5S-F-F-AG` = 1.5-story single-family with
     attached garage) tell you what the existing structure actually is.
2. **Utilities and zoning** — confirm public sewer vs. septic (SDL utilities
   row, or just ask the user). Zoning: never rely on an old tax map — request
   the zoning verification letter from the town (zone district, FAR, coverage
   caps, established front-yard depth). Westfield has required a Zoning Permit
   Application before any construction permit since Dec 2025. If the town's
   code is on eCode360 (common for NJ towns) it bot-walls every direct HTTP
   variant (base URL, `?print=true`, alternate paths all 403) — use Wayback
   CDX with a trailing `*` on the section URL to find the newest snapshot
   (e.g. `cdx/search/cdx?url=ecode360.com/33926340*`) and fetch
   `web.archive.org/web/{timestamp}/{url}`; cite the snapshot date, editions
   drift. `blocked-page-recovery` covers the general ladder.
3. **Comps** — SearXNG (`https://searx.tranquillo.casa/search?q=...&format=json`)
   for recent sales: Realtor/Redfin/Trulia/nj.com snippets carry price,
   beds/baths, sqft, year built. Search the subject's exact street FIRST
   (and mine SDL first — below; Asif has access and will bring these in).
   (`"<street name>" + sold / new construction`) — same-street new builds
   anchor $/sqft far tighter than whole-town comps and routinely redefine
   the value range. Weight the last 12 months, same-town new builds and top
   renovations; derive $/sqft from new-build sales, not from Zestimates. If a
   If a snippet is thin, fetch the listing via Wayback and parse its
   `application/ld+json` RealEstateListing block — price, beds/baths,
   square feet, year built, and full description in one place.
   - **SDL (sdl.nj.gov, NJ State Data Link) is the richest primary source** —
     Asif has access (he brought the 152 Harrow permit record himself).
     Construction-permit records: submitted/issued/CO/closed dates = real
     build duration (152 Harrow: 14 months, sold 8 wks after CO); declared
     construction cost = fee-calc figure, treat as a FLOOR (152 declared
     $319K vs realistic $500K+); zoning/engineering approval trail.
     Sales history: the investor's land purchase price + full timeline.
   - **Reconstruct the investor's P&L, don't just quote sale $/sqft:**
     sale price includes land + build + carry + broker + the flip's profit.
     Sticker $/sf includes the lot — on small Westfield lots the effective
     building $/sf is 40–60% lower (152: $1,082 sticker vs ~$560–610
     effective; investor net ≈$90–190K, 5–12% RoC over 23 months). A user
     with investor instincts (Asif) WILL flag "the $2M includes the
     builder's profit" — present the land/build/profit decomposition
     proactively.
4. **Floor plans of sold comparables** — public sites drop floor-plan images after a sale; the MLS photo CDN returns 404 (even with a listing-page referer), Wayback has no captures of the CDN files, and IDX portals (Corcoran, NJ Realty Pros, Heart to Home) load galleries via app APIs that return empty HTML to curl/headless. The reliable route: fetch the Redfin page via headless Chromium (see `blocked-page-recovery`/`headless-chromium-render`) — its embedded JSON (double-escaped, unescape `\u002F`/`\u0022` with `codecs.decode(seg,'unicode_escape')` wrapped in try/except) carries `shortCaption`/`longCaption`/`tags` for every photo, including the ones tagged "Floor plans" — enough to reconstruct the layout (rooms per level, suite arrangement). Then offer to obtain the actual drawings through a licensed agent pulling them from the regional MLS (free to them) and say the drawings themselves are no longer publicly reachable. For room/bath layout advice at a given size, recommend the product that the local new-build market actually pays for (main-floor primary suite is the highest value feature), not a generic layout.
5. **Cost model** — start from the local construction $/sqft band (Westfield
   ~$220–375), then add line items: demo (more if slab break-out),
   architect/engineering, permits + ZPA, site work/landscaping, 10% contingency,
   and construction-loan interest — the biggest swing factor (~8% for 18 months
   on $1.3M ≈ $150–180K). Resolve cash vs. financed BEFORE finalizing the
   number; the answer differs by that amount.
6. **P&L and business structure** — a flip is dealer income: ordinary + state
   + SE tax (budget ~50% of the gain), no 1031. If the user will manage builds
   as a business, the NJ Home Improvement Contractor (HIC) license comes before
   signing sub contracts; use a per-flip LLC. For the first build, keep a
   licensed GC as contractor of record — the user manages design/finishes/
   schedule, not the trades directly.
7. **Deliverable format** — bottom line up front, range with a planning
   number, short "what's still unknown / next steps" list. Terse; no filler.
8. **Architectural drawing set review (pre-bid)** — when the user sends
   drawing sheets (site plan, floor plans, elevations, sections) and asks
   for a review or specifically asks whether the plan accommodates HVAC:
   - **Vision technique for sheet photos**: architectural sheet JPGs
     (photo of a paper/PDF print) are tall-and-narrow (~600×1300 px) with
     small text. Upscale first: `sips -z 3840 1767 in.jpg --out big.jpg`
     (note: `-z` = exact H×W; `-Z` = max-dim), then PIL to cut into 4–6
     horizontal bands (`im.crop((0, y1, w, y2))` per band), then
     vision_analyze each band. Never send the full upscaled image to
     vision_analyze — it times out above ~2000 px on either dimension.
   - **Site plan**: extract the Zoning Summary table (code/existing/
     provided for every row), habitable area totals, A/C pad location,
     parking count, setbacks. Cross-check the "provided" column against
     the ordinance caps from step 2 — if any line is at or above ~99.5%
     of the maximum, the footprint is locked (see zero-margin pitfall).
   - **Floor plans**: identify the duct infrastructure — stair void /
     "Open Below" (main supply riser chase), put-down stair (basement
     return route), mechanical/utility room location and whether the
     actual equipment (furnace, AH, water heater) is drawn in it, laundry
     placement, and ceiling heights implied by the story heights on the
     elevation. See `references/plan-review-checklist.md` for the full
     HVAC and mechanical checklist.
   - **Elevations**: check for condenser pad, flue/vent, exhaust
     penetrations (baths, range, dryer), and a mechanical schedule. If
     absent, list each as an "add before GC bid" item.
   - Deliver: what's correct, what's missing, and the specific items the
     architect must add before the set goes to bid.

## Pitfalls

- Never present data from a document you could not actually read (scanned map,
  timed-out vision call) — say it was unreadable and name the authoritative
  source instead.
- **Critical numbers need two vision passes**: for account/routing numbers,
  prices, or any digits where a mistake misdirects money, run vision_analyze
  once on the full render and again on a high-DPI crop of just the boxed
  field, and report only what both passes agree on. A single pass at low DPI
  can misread digits.
- Zestimate ≠ market value; use recent sales for comps, Zestimate only as a
  sanity check.
- National construction averages do not apply to North Jersey; use local data.
- Point-in-time market data goes stale fast — re-verify before any money
  decision; date-stamp any stored baseline.
- **Formula workbooks sent to the user over a messaging channel**: openpyxl
  writes formulas with no cached results, so preview panes that don't
  recalculate (Telegram/mobile viewers) show blank cells and the user sends
  the file back asking why. Before delivery, evaluate headlessly —
  `pip install formulas`; `formulas.ExcelModel().loads(f).finish()
  .calculate()` (its result keys uppercase sheet names) — then inject `<v>`
  cached values into each sheet's XML alongside the kept `<f>` formulas, so
  every viewer shows numbers and Excel still live-recalculates on edit.
- **Audit formula cells before that evaluation**: any string that looks like
  a reference but lacks a leading `=` (e.g. `'Assumptions'!B31`) is stored as
  plain text and silently breaks every dependent formula, and a formula that
  references its own cell is circular — both surface only as downstream
  blanks. Run the evaluator before shipping; it surfaces whatever is left.
- **Bake only clean values**: the evaluator returns Excel errors as strings
  (`#DIV/0!`, `#REF!`); writing one into a `<v>` cell produces XML that
  openpyxl and most viewers cannot parse, making the workbook undeliverable.
  Inject cached values only for numeric/boolean results — fix the failing
  formula first or leave the cell to live recalculation.
- **No raw openpyxl `delete_rows`/`insert_rows` on sheets containing
  formulas**: they do not rewrite references, so surviving formulas point at
  shifted or emptied rows and resurface as stale `#REF!`/`#DIV/0!` on the
  the next evaluation. Use the xlsx skill's `xlsx_restructure.py`
  (reference-shifting) or rewrite the affected formulas by hand first.
- **Zero-margin zoning**: when the design uses ≥99.5% of both FAR and
  coverage maximums, the footprint is locked. Any scope change that adds
  area (bigger garage, porch extension, added room) breaks zoning and
  requires a variance. Flag this the moment you see the numbers on the
  site plan — it constrains the entire design phase and must be stated
  before the user discusses changes with the architect or GC.
