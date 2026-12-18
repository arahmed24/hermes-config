# Overseas property income for a UK resident (foreign returns & foreign tax credit)

UK-resident landlords must declare foreign rental income on the UK return, in the same property-income regime as domestic letting — but three adjustments change almost every line coming from a foreign tax return.

## First move

Get the **foreign tax return** (e.g. Canada T1159-E, section 216 election) and decode it line by line before quoting any figure. It is the source document for rent, expenses, and the foreign tax paid — but it is **not** the UK treatment. Present three distinct bases explicitly so the user never conflates them: (1) the foreign net income the foreign authority taxed, (2) the UK profit after UK adjustments, (3) the foreign tax payable that becomes a UK credit.

## UK adjustment table (per line of the foreign return)

| Foreign line | UK treatment |
|---|---|
| Rent received | UK income, converted to GBP (see FX below) |
| Management / admin / accountant fees | Deductible (management duties) |
| Property/occupancy tax (municipal, condo management fee) | Deductible |
| Insurance | Deductible — verify the policy covers the foreign let |
| Interest & charges | **Split:** interest → 20% UK tax credit (NOT a deduction, same as UK loans); bank charges → deductible |
| Depreciation / CCA / capital cost allowance | **Add back** — UK property income allows no depreciation |
| Travel & expense | Allowable only for landlord-duty travel (inspections, repairs, tenancy matters); a holiday that included a visit is only partly allowable — ask what it was for |
| Foreign tax paid on the net | **Foreign tax credit** against UK tax on that income (no double tax) — confirm it was actually paid |

## Timing & FX (cash basis, per payment)

- UK tax follows the **UK year (6 Apr – 5 Apr)** of when each item was actually received/paid — NOT the foreign calendar year. Get per-item dates; if only an annual statement exists, allocate sensibly and flag the assumption.
- Convert each item at the rate when it was received/paid. HMRC's published monthly average rates are the defensible choice; a clearly-flagged annual average is acceptable only when monthly dates are unavailable.
- **Concrete source that works:** the ECB-backed `frankfurter.app` API accepts a date range — `https://api.frankfurter.app/2025-04-06..2026-03-05?from=CAD&to=GBP` (use `curl -L` to follow the redirect) — and returns per-day rates. Average those across the UK year for a defensible single rate when you only have an annual statement; if you have per-payment dates, convert each at its own day's rate instead. State the rate and period used on the schedule so the accountant can swap in monthly rates without re-deriving.

## Canada, non-resident landlord (section 216) notes

- The **T1159-E** is the election: line 12600 = net rental → taxable income; 2025 first-band rate 14.5% + **48% non-resident surtax**, due 30 April of the following year. The total federal tax is the amount to credit against UK tax — confirm payment was made.
- **If net rental > gross rent − current-year expenses, the gap is CCA.** The return often does not show the CCA line — ask the preparer for the work papers (e.g. Form T776) before the UK add-back figure is known.
- Prepare only the UK side + the credit. The Canadian filing itself is the foreign preparer's job — advise, do not do it.

## Gates (no-assumptions stance applies doubly here)

- Confirm the user's **length of UK residence** (the long-residence rules restrict deductions on foreign property) and that the property is **personal, not company-held**.
- Present the foreign-property work as **prepared for review by the user's UK accountant**, not as final — the interest-credit × foreign-tax-credit interaction is niche enough that a professional sign-off belongs in the process, per the standing no-assumptions rule.
