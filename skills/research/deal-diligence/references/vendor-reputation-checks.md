# Vendor reputation checks

Source list + fallbacks for the "is this brand legit?" half of deal diligence.
Use when the user asks about a sale from a named vendor (not a specific listing).

## Source ladder (pull in parallel)

1. **Vendor's own sale page** — scope of the sale, per-SKU prices, discount depth.
   "Up to 25% off" on a collection page ≠ every item discounted; check per-SKU
   before quoting a number. Shopify stores: `/products/<handle>.js` gives clean
   per-variant `price` / `compare_at_price` / `available`.
2. **Review aggregators** — Trustpilot score + count. Direct curl usually 403s;
   search-result snippets of the same page carry the score. Cite as "reported".
3. **Complaint channels** — BBB profile (complaint count + topics), forum threads
   (DIY Solar Forum, Reddit, brand-specific groups). Forum titles like "buyer
   beware" / "DO NOT BUY" are worth reading even when the thread itself 403s —
   the search snippet often carries the complaint summary.
4. **Independent expert review** — the tiebreaker. For solar: Will Prowse
   (willapproved.com), invertergeek.com brand pages. An expert who has actually
   tested the hardware outweighs aggregate scores.
5. **Affiliate roundup sites** (review blogs, discount aggregators) — they
   republish Trustpilot/BBB aggregates, useful when the originals are walled,
   but check for affiliate incentives before trusting the number.

## Weighting complaints

- Vague bad vibes ("they're sketchy") ≈ noise.
- Concrete stories with specifics (amounts spent, warranty response times,
  shipping failures) = real signal.
- Complaint PATTERN matters: stock/shipping communication + warranty support
  = a support-quality problem, not an authenticity problem. Products can be
  good while support is bad — report both.

## Blocked-source fallbacks

Trustpilot, DIY Solar Forum, and similar community sites 403 plain curl.
Do NOT conclude "no data" from a 403. Fallback ladder:
1. Search-result snippets of the blocked page (SearXNG or direct search)
2. Independent roundup/mirror sites that republish the aggregates
3. The vendor's own warranty/returns page (often reveals policy limits)

## Verdict shape

Balanced good/bad split, then a use-case-tied recommendation:
- DIY-tolerant buyer who can self-rescue → budget vendor is viable.
- Support-dependent buyer → established brand or US reseller with real RMA.
Ask what the purchase is FOR before recommending; the verdict changes with it.
