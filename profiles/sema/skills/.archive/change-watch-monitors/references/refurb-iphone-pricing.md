# Worked instance: Back Market UK refurb iPhone prices

Live instance of the monitor pattern; source and extraction details that cost real time to find.

## Source & extraction

- Listing page: `https://uk.backmarket.com/apple-iphone` — renders ~29 models (iPhone SE → 17 Pro Max), each with several listings at different grades/conditions.
- Prices are client-rendered: plain `curl` gets names but no prices. Playwright (persistent `user-data-dir`) works. Reliable extraction: query the per-model product-card anchors, walk up to the card container, and pair each model name with the FIRST `£` price text inside that container (lowest listed price per model).
- The page's JSON-LD has no per-card price fields — don't rely on it.
- The 16e card uses a different href fragment than the others; include it explicitly in the tracked-model list.

## Value-analysis framing the user accepted

Present per model: lowest refurb price vs typical new RRP, and the saving %. Then a ranked recommendation: best value (current-gen non-Pro at 30%+ off), best features-per-pound (prior-gen Pro at 45–50% off — it carries the premium hardware: pro cameras, 120Hz display, premium metal), best budget (2-year-old base model). Explicitly flag models where refurb saves <15% (latest-gen) as NOT worth refurb. Caveat to always include: aim for "Excellent" grade (90%+ battery health) and check seller ratings; cross-check Cynopsis/Zed if the user wants alternatives.
