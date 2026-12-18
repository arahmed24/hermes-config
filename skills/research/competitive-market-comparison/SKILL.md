---
name: "competitive-market-comparison"
description: "Use when comparing firms on price, units, or revenue."
version: 0.1.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Competitors, Market-Research, Pricing, Units, Revenue]
    related_skills: [competitor-news-monitor, deal-diligence, grounded-citations]
---

# Competitive Market Comparison

Answer "who is winning, and on what measure?" with sourced, like-for-like numbers. A price cut, unit share, ASP, and revenue share are four different claims — test each separately instead of letting one stand in for competitiveness overall.

## When to Use

- One-off comparisons of companies or products across countries/markets.
- "Is X cheaper in A than B?", "Can X compete with Y?", "Who sells more / makes more?"
- Price-differential questions needing list vs street price, tax basis, and currency normalization.

Don't use for: recurring competitor watches (use `competitor-news-monitor`), or a single listing's buy/no-buy diligence (use `deal-diligence`).

## Procedure

### 1. Freeze the comparison contract before searching

Record: companies/products, exact SKU/config (model, storage, variant), geography, period, and each metric's basis. Most wrong comparisons are scope errors, not arithmetic errors.

### 2. Retrieve on a source ladder

1. **Prices:** official regional stores and filings first; reputable trackers/press reproducing official list prices second; aggregators last.
2. **Units/ASP/revenue/share:** the specialist tracker for that industry (e.g. Counterpoint, IDC, Canalys, Omdia for handsets) plus company IR/filings for reported revenue. Name the tracker in the answer — firms differ in methodology and channel coverage.
3. Use the configured search (here SearXNG JSON: `curl -s "https://searx.tranquillo.casa/search?q=<query>&format=json"`, parse title/url/snippet) to find sources, then extract the page for any load-bearing figure; a snippet supports only what it literally says.
4. Empty, degraded, or blocked results are a coverage gap, not an empty market: rephrase the query, try another tracker, or use search snippets of the blocked page. Never fill a blocked official/aggregator page from memory.

### 3. Normalize money explicitly

- Keep the native-currency price primary; show any conversion as secondary, computed with a tool (never mental FX), stating the rate and its date.
- State the tax basis on every price: many markets quote tax-inclusive shelf prices while US list prices exclude sales tax. Compare like-for-like, or label the comparison approximate and say why.
- Separate **official list price** from **street/promotional price** (festival sales, carrier subsidies, channel discounts). A temporary promo cut is not a list-price slash; say which is moving.

### 4. Normalize volume and value metrics

- Keep four measures in separate columns: units (shipments vs sell-through/activations — say which), ASP, revenue, and shares. Unit share and revenue share routinely tell opposite stories.
- Derive ASP (= revenue ÷ units) only when both inputs share the same period, geography, product segment, and ideally the same tracker methodology.
- Never mix quarters and years, or home-market and global figures, in one table without labelling each cell's scope and period. Flag seasonality before annualizing a quarter.
- Home-market leadership is not global leadership. Report each geography separately.
- If a company does not report the segment (bundled into a wider division), say "not separately disclosed" — do not estimate it as a fact.

### 5. Decompose the user's premise

Break a premise like "X can't compete and is slashing prices" into testable sub-claims — list-price change, street-price change, unit trend/share, ASP/revenue trend — and verdict each on its own evidence. A firm can lose unit share while raising ASP and revenue; report that split rather than a single winner.

### 6. Synthesize

Per geography/period: price (native + tax basis), units + basis, ASP, revenue/share, each cited inline. Close with the strategic read separated from the measured facts, and name what is confidence vs interpretation. See `references/market-metrics.md` for definitions and source hierarchy.

## Pitfalls

- **Comparing a tax-inclusive price to a pre-tax list price as if equal basis** — the gap you report may be mostly VAT/sales-tax treatment, not strategy.
- **Treating a seasonal promotion as a permanent price cut** — check whether the discount is event-bound before calling it a response to competition.
- **Mental currency conversion** — compute conversions with a tool and state rate/date; FX drift invents or erases small differentials, which are often the entire question.
- **Blending scopes in one sentence** ("leads with 23%" meaning home market, beside a global figure) — label geography and period on every figure.
- **Inferring a missing segment number** from a bundled division total — label it undisclosed instead.
- **Concluding from a blocked or empty page** — rephrase, switch source, or report the gap.

## Verification

- [ ] Every price names SKU/config, market, currency, and tax basis; every conversion shows rate + date.
- [ ] Units, ASP, revenue, and shares are separate, each with period, geography, and basis.
- [ ] No derived ASP mixes periods, geographies, or methodologies.
- [ ] Undisclosed segments are flagged, not estimated.
- [ ] Each sub-claim of the user's premise got its own verdict with a citation.
