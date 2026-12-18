# Opportunity scoring, openFDA grounding, and unit economics

## Scoring model

Use the weights given in the assignment exactly (must sum to 100). Reference implementation used:

| Criterion | Wt | Source |
|---|---|---|
| Annual market spending | 15 | CMS: log10(allowed), min–max normalised |
| Annual product volume | 10 | CMS: log10(units), min–max normalised |
| Recurring revenue potential | 15 | curated replacement interval; penalise non-recurring profiles |
| Estimated manufacturing margin | 15 | curated per subcategory |
| Manufacturing simplicity | 10 | curated per subcategory |
| Regulatory simplicity | 10 | curated, then corrected vs openFDA |
| Product improvement potential | 10 | curated per subcategory |
| Market growth | 5 | CMS: 5-yr CAGR banded |
| Competitive landscape | 5 | 1 − top-5 supplier share where observable, else supplier-count proxy |
| Distribution/logistics simplicity | 5 | curated per subcategory |

Rules:

- Curated inputs live in a plain editable JSON (`scoring_inputs.json`) keyed by subcategory/code-family — normalise case before lookup; log how many codes fell back.
- Missing curated entry → neutral 50 + Low evidence confidence. Absence of evidence is never scored favourably.
- Report three scores: market attractiveness (data-driven), feasibility (judgement + regulatory), combined opportunity score.
- Sensitivity: double each of the top weights in turn; report rank stability. Typical finding: top tier stable under margin/recurring weightings, unstable under market-size-only weighting (promotes capital equipment that fails feasibility).
- Exclude from manufacturing candidacy: J-code drugs (immune globulin, inhaled solutions, insulin), pharmacy dispensing fees, parenteral nutrition — pharmaceutical, not device, opportunities.

## openFDA device classification grounding

API: `https://api.fda.gov/device/classification.json` — search by device name / product code. Capture: device_name, device_class, product_code, regulation_number, submission_type (510(k)/PMA/exempt), GMP-exempt flags, retrieval date. Save as a CSV evidence file referenced by the report.

Pitfalls:

- HCPCS ≠ FDA classification. One HCPCS can span classes; several HCPCS can share one product code. Map by product family, cite the record used, require per-SKU confirmation.
- Exact-name queries miss often; broaden (substring/shorter terms) and retry — aim for a live record behind every regulatory claim in a top-20 profile.
- Headline trap: invasive CGM sensors are **Class III, PMA** (product codes PQF, PZE, MDS, SFI), not 510(k) — $2B market, effectively incumbents/contract-manufacturing only.
- Attractive-profile pattern to verify per family: ostomy barriers, PAP accessories, non-drug dressings, compression garments, diabetic footwear → Class I, often 510(k)-exempt and GMP-exempt.

## Unit economics — assumption ledger (never hide these)

CMS claims cannot reveal manufacturer cost. State every multiplier:

| Assumption | Example value | Status |
|---|---|---|
| Medicare allowed : manufacturer price | ÷ 2.4 | analyst assumption, unverified |
| Manufacturer gross margin | 42% | analyst assumption |
| Purchased material share of COGS | 55% | analyst assumption |
| Penetration scenarios | 0.1/0.5/1/5/10% of billed units | sensitivity scaffold |

- Deliver profitability-vs-penetration sensitivity charts, not point forecasts.
- Omit (label as not estimated) initial capital, tooling, accreditation and regulatory-submission costs unless actually researched/quoted.
- Allowed $/unit spans ~250× across codes ($2–$634) due to billing conventions (per unit/day/month) — never compare $/unit across families without that caveat.

## Evidence labels

Tag every claim class in the report: Observed (CMS/openFDA) · Calculated (derived, method shown) · Estimated (method + coverage shown) · Assumed (analyst judgement, in the ledger). Unavailable items (brand/manufacturer share, SKU-level 510(k) status, recalls/MAUDE, patent FTO, accreditation/bidding status, verified tooling quotes) are listed as required follow-up research — never filled in plausibly.
