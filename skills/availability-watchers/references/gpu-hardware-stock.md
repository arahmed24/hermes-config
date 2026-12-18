# GPU hardware stock watching

Scarce-GPU watches have a different noise profile than product price watches:
the market is permanently saturated with 3–6× MSRP listings, so "in stock"
carries no signal. The signal is a **deal** or a **channel event**.

## Alert triggers (pick per card)

- **Near-MSRP deal**: price ≤ ~1.25× MSRP (e.g. ≤ $2,500 for a $1,999 card).
  Below that, alert immediately with model/retailer/price/link.
- **Founders Edition restock**: NVIDIA marketplace listing appearing at MSRP.
  Treat any FE row as an alert regardless of price parsing.
- **MSRP-channel restock**: Best Buy / Micro Center appearing in stock. These
  are the only mainstream channels that sell at/near MSRP; Amazon/Newegg/B&H
  listings at 3× MSRP are the baseline, not news.

## Sources

- **NowInStock.net** is the best single-source aggregate: one page lists every
  major retailer's SKUs with stock + price (`/computers/videocards/nvidia/<card>/`).
  Parse rows: model | retailer | stock | price. ~129 listings for a hot card.
  It does NOT reliably show Best Buy/Micro Center in-store pickup — layer those
  directly only when needed.
- Direct retailer scrapes (Best Buy search, Amazon search) hit bot walls hard;
  product pages (`/dp/ASIN`) fare better than search pages.

## Baseline discipline

Record the in-stock count and price spread at setup time. A watcher whose ALERT
condition is "in_stock_count > N" will fire on day one — N must exceed the
observed saturated-market count, or better, drop the count trigger entirely and
keep only deal/channel triggers.
