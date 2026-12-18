---
name: medicare-dmepos-analysis
description: "Use when analyzing CMS DMEPOS claims for markets."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [Research, Healthcare, CMS, DMEPOS, Market Intelligence]
    category: research
    related_skills: [grounded-citations, xlsx, pdf]
---

# Medicare DMEPOS Market Analysis

Analyze CMS Medicare Part B DMEPOS public-use files (Geography & Service, Referring Provider & Service, Supplier & Service) into a reconciled market report: national sizing, product categories, geography, specialties, suppliers, recurring consumables, manufacturing opportunities, and unit economics. Load `grounded-citations` too — regulatory and policy claims need the same evidence discipline as the claims data.

Deeper detail lives in `references/cms-aggregation-and-suppression.md` (dataset grains, suppression, reconciliation recipes) and `references/scoring-and-regulatory.md` (scoring model, openFDA grounding, unit-economics assumptions).

## When to Use

Use when asked to size or rank Medicare DMEPOS markets, find medical-device manufacturing or private-label opportunities in CMS claims data, build HCPCS product masters / category taxonomies, or produce a DMEPOS market-intelligence report (national, geographic, specialty, supplier, recurring-consumable, or opportunity-scoring cuts). Also use when a user supplies CMS DMEPOS public-use files in a local directory and asks what the data says.

Skip for: general healthcare news, single-product price checks (use `deal-diligence`), or clinical questions — this skill is claims-data market analysis, not medicine.

## Standing rules (apply to every run)

1. **National size comes only from `Rfrg_Prvdr_Geo_Lvl='National'` rows.** Never add state rows to national rows, and never add the referring-provider or supplier datasets to the geography dataset — they are the same claims viewed from another angle. *Why:* state sums run ~0.6% below national under suppression, so mixing grains double-counts and silently breaks every total.
2. **Allowed ≠ paid, always reported separately.** Allowed includes beneficiary/other-payer amounts; paid is Medicare's share. Submitted charges are yet a third number — never substitute one for another.
3. **Never sum beneficiary counts across codes to estimate unique patients.** Suffix every such column `_NOT_unique_patients`. *Why:* a DMEPOS patient normally has several products, and counts <11 are suppressed.
4. **Distinct counts are not cross-code sums.** A supplier or referring NPI appearing in 30 HCPCS codes counts once as a headcount. Report distinct NPIs from the provider/supplier files; label any summed-across-codes figure as inflated indicator, never as people.
5. **Categories must be mutually exclusive at every level**, so segment, category and subcategory roll-ups each reconcile to the national total exactly. Assert this in code.
6. **Missing evidence scores neutral, never favourable.** In opportunity scoring, an absent judgement gets 50 and drops the evidence-confidence rating. *Why:* scoring unknowns as opportunities manufactures false shortlists.
7. **State assumptions instead of inventing costs.** Tooling, capital, accreditation and submission costs must be researched to a quotable standard or explicitly omitted — a plausible-looking invented number is worse than a gap. *Why:* the reader will put real money behind the figure.

## Procedure

### 1. Establish storage first
- Ask/confirm the project root, then check whether it is SMB/NFS. **DuckDB database files cannot live on SMB** (no file locking) — keep the `.duckdb` file on local disk and mirror scripts/data/charts/deliverables to the share. **Keep the Python venv local too**; copying thousands of small files over SMB is extremely slow. State this split plainly rather than letting the user assume everything moved.
- DuckDB over a network share for reads (parquet/CSV) is fine; only the writable DB file must be local.

### 2. Inventory the supplied years, then fill gaps from CMS
- Inspect schemas and row counts of every supplied file before writing analysis code; column names in these files drift between years and tables.
- If only the latest year is supplied locally, **fetch prior years' Geography & Service files from the data.cms.gov API** so YoY/CAGR are computed, not implied. Provider- and supplier-level files may exist only for the latest year — if so, specialty/supplier *growth over time* is out of scope; say so instead of faking a trend.
- Read the CMS methodology PDFs/dictionaries for field definitions, suppression rules and aggregation semantics — do not guess semantics from column names.

### 3. Load once into a warehouse, verify grain
- Land files as parquet + one DuckDB database. Verify the declared grain is unique (e.g. geo: year × geo-level × geo-id × HCPCS × rental indicator; ref: NPI × HCPCS × rental).
- A HCPCS code legitimately appears twice per year as rental Y and N. The product master collapses to one row per code and keeps rental dollars as a separate ratio — documented, intentional, not an aggregation error.

### 4. Reconcile before analysing
- Recompute dollars as `Avg_*_Amt × Tot_*_Srvcs` and compare to stored totals (allowed, paid, submitted). They should agree to ~0.000000%; investigate anything else.
- Reconcile state-sum vs national and provider/supplier observable totals vs national; report coverage percentages. Observable < 100% is expected under suppression — quantify it, don't hide it.

### 5. Hunt structural breaks before ranking
- Plot/inspect the full multi-year series for top codes. Flag any code that is flat for years then jumps an order of magnitude (canonical examples: a catheter code flat ~$55M/yr for 9 years then $3.9B; a dressing code flat ~$30M for 10 years then $829M). These are code-definition/payment-policy discontinuities, not organic growth.
- Never winsorise them away and never build volume models on the break years; flag them in every ranking they distort and list the CMS policy research still required.

### 6. Build a commercial taxonomy, not RBCS alone
- Assign every HCPCS code to Segment › Category › Subcategory + demand profile (recurring consumable / reusable / durable capital / custom-manufactured / mixed) by priority: **explicit HCPCS range → description keyword → CMS RBCS fallback**. Record the winning rule per code in a `Class_Basis` column so any assignment can be traced and challenged.
- RBCS pools unrelated products into an "Other DME" bucket — using it as the primary spine destroys commercial segmentation.
- Validate mappings against clinical reality at family level (e.g. concentrators are not wheelchair accessories; CGM supply allowances are not finger-stick glucose strips). Mistakes here move billions between categories.

### 7. Analyse each cut on its own observable base
- **National/product:** size, units, $/unit, growth (apply minimum-dollar/activity thresholds so tiny-base CAGRs don't top growth rankings).
- **Geography:** supplier-state location, *not* beneficiary residence — say so in the report. Use state rows for share only.
- **Specialty:** normalise free-text specialties to canonical groups programmatically (retain raw strings); present totals as shares of the observable base only, since suppression leaves a large unobservable share.
- **Suppliers:** NPI ≠ company and NPI ≠ manufacturer. Concentration metrics (top-5 share, HHI) are estimates — suppression hides small suppliers, biasing toward apparent concentration. Label columns `*_estimate_*`.
- **Recurring consumables:** replacement interval × units drives the economics; this bucket is typically ~2/3 of allowed dollars and should anchor the entry thesis.

### 8. Score opportunities with auditable inputs
- Use the assignment's weights exactly if given (they must sum to 100). Operationalise data-driven criteria from CMS numbers; put judgement criteria (margin, manufacturability, regulatory simplicity, improvement potential, distribution) in a **plain editable JSON input file** so re-weighting is a re-run, not a rewrite.
- Report sub-scores separately (data-driven market attractiveness vs feasibility) plus a combined score, plus an evidence-confidence rating.
- Run a sensitivity pass (double each major weight in turn) and state which conclusions are stable vs weight-dependent.
- Exclude non-device billings from manufacturing candidacy: J-code drugs, pharmacy fees, parenteral nutrition. Presence in a DMEPOS file does not make something manufacturable.

### 9. Ground regulatory claims in live FDA data
- Query the **openFDA device classification API** per product family for device class, product code, regulation number, submission type and GMP-exemption flags; save records as citable evidence with retrieval date.
- **A HCPCS code does not map 1:1 to an FDA classification** — map by product family, cite the record used per profile, and tell the reader to confirm per SKU. Do not assert 510(k) pathways from memory: invasive CGM sensors, for example, are Class III/PMA, which closes that opportunity to a new entrant.

### 10. Unit economics as an explicit assumption ledger
- CMS data cannot reveal manufacturer cost. Every multiplier (e.g. allowed ÷ channel-ratio = manufacturer price; assumed gross margin; material share of COGS; penetration scenarios as % of billed units) goes in a visible assumptions table with sensitivity charts. Medicare allowed amount is not a selling price — say so wherever $/unit appears.

### 11. Deliverables and end-to-end verification
- Standard set: executive summary, top-opportunity profiles, product master, category/geography/specialty/supplier analyses, ranking CSVs (top by allowed, recurring, fastest-growing), shortlists, methodology & assumptions, data-quality/validation report, multi-sheet XLSX workbook, charts, self-contained HTML report + PDF.
- **Run every generator end-to-end and check the output file exists before claiming it.** The classic failure: a report script reading a `.parquet` with `read_csv()` dies at the last stage after all analysis succeeded. Match reader to file type (`read_parquet`/`read_csv`), and deliver the PDF via headless Chrome `--print-to-pdf` only after the HTML renders.
- Embed charts as base64 in the HTML so the report is one portable file; the dashboard table (filterable/sortable) can embed the scored universe as JSON.

### 12. Supplier ownership & succession addendum ("leading providers", retirement-ready owners)
- **Merge name variants before ranking companies.** The same organization bills under several punctuation/spelling variants of its name; aggregate by name prefix first, then count distinct NPIs and states across the merged set. Ranking raw name strings fragments one company into several mid-table rows.
- **Show each company's top HCPCS and flag break-code share.** Single-NPI distributors topping the supplier file are usually billing the structural-break codes (CGM supply allowance, intermittent-catheter-with-insertion-supplies, alginate dressing families) — say so in the table; a break-code-driven total is not evidence of company scale in the ordinary sense.
- **Tier ownership evidence, never assert ages.** Tier A = founder transition documented in a retrieved source (company leadership/about page, press). Tier B = independent owner-operator shape (1–5 billing NPIs at large observable volume, no parent found) — label these *diligence candidates*, explicitly stating that no succession/retirement evidence was found. Tier C = corporate subsidiary, platform, or public — succession risk lives at platform level. Do not infer an executive's age or retirement intent from company age or tenure alone.
- **Retrieval discipline:** search engines throttle after a burst of dozens of queries (multiple engines return zero results). Space queries out and fall back to fetching company leadership/about pages directly; only pages actually fetched may carry grounded-citations evidence quotes. Snippet-only claims get `[unverified]`. State when absence of succession news reflects limited retrieval, not proof that none exists.
- **Unmounted share ≠ blocked work.** If the SMB project root is not mounted, build the addendum from the local mirror (COMPUTE data/parquet) and deliver it as a labelled drop-in section with CSV, rather than stalling on a remount.

## Pitfalls
- **Ranking suppliers by raw name string** fragments one company across its punctuation variants and understates every platform — merge variants by prefix and count distinct NPIs across the merged set.
- **Calling a single-NPI distributor "leading" without its top-HCPCS context** — break-code billing (CGM/catheter/dressing families) can put a one-person mail-order operation atop an allowed-dollar ranking; flag the code mix every time.
- **Asserting retirement-readiness from company age or founder tenure alone** manufactures a shortlist from vibes — an owner-operator structure makes a company a *diligence candidate*; only a retrieved succession/retirement source makes it Tier A.
- **Summing across codes to count people.** Suppliers/referring providers summed over HCPCS codes inflated headcounts by ~20–30× in one run (1.19M vs 55,598 distinct). Always `COUNT(DISTINCT npi)`.
- **Trusting the latest two years.** Structural breaks concentrate at the end of the series; a flat-then-71× code will top every growth ranking and poison volume forecasts.
- **Formatting per-unit dollars with a $M formatter** — yields "$0.0M per unit" in an executive summary. Format by magnitude.
- **Case-sensitive lookups against curated inputs** silently fall back to neutral scores. Normalise keys and log fallback counts.
- **Claiming deliverables from the plan.** A written script is not an output; verify files on disk (name, size, sheet/row counts) before reporting completion.
