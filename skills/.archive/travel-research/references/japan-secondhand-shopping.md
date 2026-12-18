# Japan Secondhand & Luxury Shopping (remote research + in-country handoff)

Deal-hunting for watches/luxury while the user is in Japan (or planning). The home machine can do most of the research; the last mile (Mercari, Yahoo Auctions, Cartier retail) is geo/JS-gated and belongs to the user's phone.

## Channel map (verified Sept 2026)

**Works from the home machine:**
- **Rakuten marketplace** (search.rakuten.co.jp, item.rakuten.co.jp) — server-rendered, and **every search and item page embeds JSON-LD** (schema.org `ItemList`/`Product` with `offers.price`, `priceCurrency`, `availability`, description). Mine it: fetch the search page, extract all `application/ld+json` script blocks, `json.loads`, walk `itemListElement`. The JSON-LD carries only the first page (~10 items); the HTML list carries more (~45) — parse both. Item pages give the spec table (型番/materials/size/condition rank) in the visible text.
- **Bing** (www.bing.com/search) — reachable, real organic results. Its `site:` filter is NOT honored here; query brand+model plainly and filter yourself.
- **Wikipedia** — model/spec baseline.
- **SearXNG (searx.tranquillo.casa)** — works when engines are up; check `unresponsive_engines` in the JSON — if only one engine (e.g. brave) answers it still returns 20 results. Spare it (watchers suspend the engine pool under hammering).

**Blocked from the home machine (user's phone only):**
- **Mercari JP** — geo-wall: a non-JP IP gets a valid 200 with a region modal and an **empty grid, even in headless Chromium with ja-JP locale**. 200+empty ≠ empty market. Hand off: search `カルティエ タンク` (add `18K`, `ブラウン`, or the model ref).
- **Yahoo Auctions JP** — results are JS-gated; typing into the search box headless did not render items. Phone only; auctions typically land 30–50k under dealer prices.
- **Cartier official** (cartier.co.jp / cartier.com) — Akamai 403 plus a broken/self-signed cert on .co.jp; Wayback holds no snapshots and rate-limits. For new-retail price: SearXNG snippets from retailers/review sites, labeled with date — or the user opens the official app in-country.
- **Watch-auction specialists** (Mecho, Suruga-Net) — DNS doesn't even resolve from the home machine. Phone only.

## Gold grading (the trap)

- "ゴールド" (gold) alone in a Japanese listing can be **vermeil (gilded silver, Ag925) or gold plating** — a different value class entirely. Solid gold = `K18YG`, `18K YG`, `750`, `イエローゴールド`. Check the 素材 (material) line on the item page, not the title.
- **Ladies ~20mm square Tanks:** Must Tank SM (quartz, 20mm), Américain SM (W260…, quartz, some sapphire crystal), Tank Louis (827…, automatic; the LC suffix = the smaller quartz variant). Francaise/Smith are different case shapes — exclude if the user wants the classic Tank silhouette.
- Condition ranks: **S** = best/near-new, **A** = very good, **B** = good. `OH済` = movement overhauled; `仕上済`/`新品仕上げ` = polished/refinished. Original **ギャランティ (guarantee card) + box + booklet** materially raises both value and authenticity confidence.
- Strap color is usually NOT part of the listing (black/white leather or gold bracelet). Budget ¥30k–40k for a replacement brown alligator/leather — at the Cartier counter or on Mercari.

## Price benchmarks (Sept 2026 — VERIFY LIVE before quoting; gold prices were moving hard then)

- Used **K18YG ladies' Tank ≈ ¥1.1M–1.3M**: Tank Louis SM automatic ≈ ¥1.18M (¥100k coupon in play), Tank Louis LC quartz ≈ ¥1.26M with full original papers.
- Must Tank SM vermeil (silver, not solid) ≈ ¥350k–550k — a different value class, label it as such.
- Américain SM pink gold ≈ ¥900k.
- New K18YG ladies' Tank retail ≈ ¥1.6M–1.8M, so a rank-S/A used K18YG at ~30% below new is the "deal" line to frame recommendations against.

## In-country handoff (the concrete next step to give the user)

1. Phone: Mercari `カルティエ タンク 18K` + Yahoo Auctions `カルティエ タンク` (sort by lowest).
2. For dealer listings: call before buying — Rakuten listings usually print the shop phone; ask about serial, movement drift (日差), and what 仕上げ covered.
3. For vintage (1980s Normale etc.): ask quartz-vs-automatic and whether the dial is original.
