# Project: Wallet Manager (working name)
**SCRAPPED by user — 10 Oct 2026. Do not work on this. Folder to be deleted once user confirms (delete was blocked on approval timeout).**
Multi-bank card manager app (UK + EU) built on Open Banking/PSD2.
Created: 2 Oct 2026. Status: **PIVOTED 2 Oct 2026 — personal use tool, not a commercial app** (owner confirmed use case: "days I can't find my wallet"). Commercial market analysis below kept for reference; the build is now a personal automation: bank card APIs + a Telegram trigger via Sema.

## One-line concept
One app to see, temporarily block, and re-enable ALL your debit/credit cards
across banks — and order replacements — without switching banks.

## CORE TECHNICAL FINDING (the make-or-break)
**UK Open Banking (OBIE standard) has NO card-management endpoints.**
Open Banking = AIS (accounts/balances/transactions, READ-ONLY) + PIS (initiate payments).
Freezing/blocking a card is a card-lifecycle action that the OBIE standard does not expose.
Consequence: a "block all cards" feature via pure Open Banking is **not possible** for the big banks
(Barclays, Lloyds, HSBC, NatWest) — at best you can deep-link users into the bank's own app.

**Where card control IS reachable (bank-specific developer APIs, non-OBIE):**
- Monzo API — card block/unblock, spending limits (well documented)
- Starling API — card block/unblock, limits, physical card order
- Chase UK API (HSBC rebranded to Chase in 2026) — card management endpoints exist in their developer API
- Some challenger banks only. Traditional banks: generally NO.
- EU/PSD2: same shape — PSD2 = AIS+PIS; no card-lifecycle. (EU has "ACPD / Open
  Banking 2.0" work in progress adding payments-over-open-payments-rail; card management
  still NOT part of it. Verify current pilot status before EU launch — was in sandbox/pilot
  phase as of last check.)

**=> The product as literally described (block + re-enable + order card for ALL cards,
all banks) is NOT buildable on Open Banking.** The realistic v1 is a hybrid:
  (a) OBIE/AIS for unified view of all cards/accounts (works for ALL banks)
  (b) deep-link "go block in bank app" for traditional banks (degraded but honest)
  (c) real block/unblock for the subset of banks with card APIs (Monzo/Starling/Chase etc.)
  (d) "ordering new cards": NOT possible via any public API for traditional banks —
      deep-link only. So scope this as "replacement flow guidance + deep-link", not API.

## COMPETITION (researched where possible; confirm with fresh app-store sweep)
Direct/adjacent existing players:
- **Copilot (US)** — the closest thing: one dashboard, blocks/unblocks cards across many
  banks. Did NOT enter UK/EU. This is the evidence the concept has product-market fit
  in a mature market, and a caution about moats.
- **Kosra (UK)** — multi-bank wallet (Monzo/Starling/Chase/Revol), launched ~2024;
  card management where banks allow. Watch closely — they are the UK incumbent of this exact idea.
- **Yolt (UK/EU)** — budgeting + bank linking; card features limited.
- **Money, Revolut, Wise, N26 (EU)** — single-bank/own-card only (each manages only
  ITS OWN cards) — not the multi-bank card-control gap.
- **Traditional bank apps** — each can manage its own cards; the pain is 3-5 separate
  apps, no unified "block everything" (e.g. phone lost) action.
- **Aggregators without card control:** Spendwise, PocketGuard, Monarch (US) — analytics only.
Assessment: the gap (unified multi-bank card CONTROL) is real but narrow; the incumbent
(Kosra) + the US proof (Copilot) mean we are late to a small niche unless we find a
differentiated wedge.

## MARKET SIZING (rough, UK)
- ~67M UK adults; ~55M+ hold a debit card; multi-card households (2+ banks) a large share
  of adults (typical UK adult holds 1-2 debit + 0-1 credit).
- Addressable (2+ card holders who manage via apps): est. 10-15M.
- Realistic capture: financial-app paid conversion 1-3%; at £3-5/mo that is
  ~£5M-£25M/yr revenue at maturity — a modest consumer app, not a category-defining one.
- Churn is the enemy (fintech consumer apps churn 3-8%/month); LTV is low without a
  B2B revenue layer.

## MONETISATION (if pursued)
1. Freemium subscription: free = view + deep-links; premium (£2.99-4.99/mo) = one-tap
   block-all across supported banks, travel-mode, family cards, alerts.
2. B2B2C: white-label the card-control layer to banks/neobanks as a widget/API
   (higher value, sticky, but longer sales cycle; Kosra/Copilot model).
3. Affiliate: card referrals (cashback cards, travel cards) — but conflicts with the
   "neutral control layer" trust position; use sparingly.
4. Data/analytics (aggregated, anonymised) — heavy GDPR constraints; not a clean line.

## VERDICT (Sema's honest read)
- **As literally scoped (all cards, all banks, via Open Banking): NOT VIABLE** — the
  Open Banking standard cannot freeze a card; traditional banks don't expose card
  lifecycle. You would ship "deep links", which is not a differentiating product.
- **As a narrowed product (unified view for ALL banks + real control for the API-
  capable banks + deep-links for the rest): VIABLE BUT SMALL and LATE** — Kosra (UK)
  and Copilot (US) already occupy it; the defensible wedge is unclear.
- **Where it becomes worth building:** if the wedge is (a) family/shared card
  management (parents controlling kids' cards across banks), (b) a "lost phone"
  emergency-mode UX that banks don't offer, or (c) B2B licensing of the control layer.
  Without one of these, expected outcome = a small app with high churn.

## DECISION GATES (don't build until these are answered)
- [ ] G1: Confirm current OBIE spec has no card endpoints (ask an OBIE/AISP partner or
      read the live OBIE spec — I was bot-walled on the site today)
- [ ] G2: Confirm Kosra's current feature set + traction (App Store reviews/downloads)
      and Copilot's EU plans
- [ ] G3: Confirm which UK banks have public card-management developer APIs in 2026
      (Monzo/Starling/Chase verified-ish; test each)
- [ ] G4: Pick the wedge (family / emergency-mode / B2B) — WITHOUT a wedge, stop.
- [ ] G5: Regulatory check: AIS provider needs FCA/PSD2 AISP registration (UK FCA
      register + EU national registration per country) — budget for it; also GDPR for
      the card-data store.
- [ ] G6: Prototype cost estimate (AISP onboarding + app + bank-API adapters) before
      committing.

## NEXT STEPS IF PROCEED
1. Fresh competitor sweep (app stores, funding announcements) — bot-walls blocked deep
   search today; retry or use a human pass.
2. Build a throwaway prototype: 1 AISP (e.g. Tink/Plaid-UK) + Monzo/Starling card APIs →
   prove "one screen, block 3 cards" end-to-end. 1-2 weeks.
3. 10 user interviews on the "phone lost, 5 apps, 20 minutes" pain to size real demand.

## PERSONAL-USE BUILD — bank inventory (provided 2 Oct 2026)
HSBC (individual + business), Barclays, Monzo, Starling, Jaja (?clarify), MBNA, Amex, First Direct, Chase, Revolut, Klarna.
NOTE: HSBC UK rebranded to Chase (personal/business) — "HSBC" and "Chase" entries likely the same bank; confirm.
"Jaja" unclear — confirm which bank (Jazzy? Zopa? something else).

### Capability tiers for remote block/unblock (verified as far as possible 2-3 Oct 2026; some docs were network-blocked)
| Bank | Route | Status |
|---|---|---|
| Monzo | Developer API — has cards + limits endpoints (docs: developer.monzo.com); official spec found in monzo/docs repo; community OpenAPI spec exists (n-at-han-k/openapi-schema-monzo) with a CARD_BLOCKED notification event | TIER 1 — verify exact block/unblock endpoints at build time |
| Starling | Developer API (developer.starlingbank.com) + official JS SDK (starlingbank/starling-developer-sdk on GitHub) with card entities | TIER 1 — verify exact block/unblock endpoints at build time |
| Chase/HSBC | Developer API (verify whether card endpoints exist in 2026) | TIER 2 — verify |
| Barclays | No public API → web-automation (fragile, ToS gray) or deep-link | TIER 3 |
| First Direct | No public API (HSBC group) → web-automation or deep-link | TIER 3 |
| Revolut | No public API → web-automation or deep-link | TIER 3 |
| Klarna | No public personal API → web-automation or deep-link | TIER 3 |
| Amex / MBNA | Credit-card issuer; no public personal API → app deep-link | TIER 3 |

### Trigger design (pending: is the phone in the wallet?)
- Core: Telegram message to Sema → block-all (tiers 1-3 as available) → confirm list
- "Found it" message → unblock-all → confirm
- Optional: auto-unblock timer; auto-trigger if phone offline/lost (needs decision)

### Credentials handling
- API keys/tokens: store ENCRYPTED in secure/ (AES-256-CBC, same as all files), never echoed in chat
- Each token scoped to the minimum (card management where possible)
