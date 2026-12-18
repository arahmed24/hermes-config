# CMS DMEPOS aggregation and suppression reference

## Datasets and grains

| Dataset | Grain | Use for |
|---|---|---|
| DMEPOS by Geography and Service | year × geo level (National/State) × geo id × HCPCS × rental ind. | ALL national sizing and ALL geography |
| DMEPOS by Referring Provider and Service | referring NPI × HCPCS × rental ind. | specialty/referral analysis only |
| DMEPOS by Supplier and Service | supplier NPI × HCPCS × rental ind. | supplier/competitive analysis only |

Prior years of Geography & Service can be fetched from the data.cms.gov API when only the latest year is supplied locally. Referring/supplier files may be available for the latest year only — then no provider-level trend claims.

## Aggregation rules

1. National totals: filter `Rfrg_Prvdr_Geo_Lvl = 'National'` only.
2. Never add National + State rows, never add provider/supplier datasets to the geography dataset.
3. Dollars: `Tot_Alowd_Amt = Avg_Suplr_Mdcr_Alowd_Amt × Tot_Suplr_Srvcs` ( likewise paid/submitted). Verify against stored totals — expect exact agreement (~0.000000%).
4. Allowed ⊃ paid: allowed includes beneficiary cost-share/other payers; paid is Medicare's share (~77% of allowed in CY2024).
5. Beneficiary columns: never summed across codes into unique patients; suffix `_NOT_unique_patients`.
6. People counts: `COUNT(DISTINCT Suplr_NPI)` / `COUNT(DISTINCT Rfrg_NPI)`. Sums of `Tot_Suplrs`/`Tot_Rfrg_Prvdrs` across codes count one supplier once per code — an indicator of code-presence, not headcount (CY2024: 1,192,410 summed vs 55,598 distinct suppliers; 8,415,678 vs 279,609 referring).
7. Rental: a code can be both rental and non-rental in one year. Product master = one row/code; keep rental share as a ratio column.

## Suppression consequences

- Beneficiary counts <11 suppressed at provider/supplier level.
- Observable coverage CY2024: supplier file ~94% of national allowed; referring file ~72%. Specialty/supplier totals are shares of the observable base and do NOT reconcile to national.
- State rows sum to ~99.4% of national (−0.61% gap). Use for geographic share only.
- Any supplier-count or concentration figure is a floor/estimate: name columns `*_estimate_*`, e.g. `hhi_estimate_0_10000`. Suppression hides small suppliers → apparent concentration is biased upward; fragmentation is understated.
- Supplier geography in the geo file is supplier location, not beneficiary residence.

## Reconciliation checklist (run before analysis)

- [ ] Stored vs recomputed totals for allowed / paid / submitted (expect 0.000000%)
- [ ] Segment, category, subcategory roll-ups each == national total (assert in code; mutual exclusivity)
- [ ] State sum vs national (expect small negative gap; document %)
- [ ] Supplier-file and referring-file observable allowed vs national (document coverage %)
- [ ] Grain uniqueness per dataset; duplicate-key check
- [ ] Code churn: distinct codes over panel, continuous subset, codes entering/leaving (growth rankings restricted to continuous codes above activity thresholds)

## Structural breaks — what to flag

Flat for many years then ≥10× in one year (or collapse) in dollars AND units, e.g.:

- A4353 intermittent catheter: ~$55M/yr × 9y → $3,907M (2023) → $1,486M (2024); units 6M → 429M → 157M
- A4352 coude catheter: $344M → $908M → $248M
- A6197 alginate dressing: ~$30M/yr × 10y → $829M (2024)
- A5057 extended-wear ostomy pouch: $16M → $146M (2024)

Treatment: keep in totals (they are real claims), flag in every affected ranking, exclude from organic-growth interpretation, and list CMS code-definition/payment-policy verification as required follow-up. Cause is not established by claims data alone.
