# SA105 / property income statement — rules of record

Reference for the `uk-property-tax` skill. UK personal (non-company) landlord, single tax year.

## The 20% mortgage-interest credit (NOT a deduction)

- Since 6 Apr 2020, landlord mortgage interest is **not** deducted from property income.
- Instead you claim a **basic-rate (20%) tax credit** on the interest element.
- The credit **reduces the tax you owe** on the property income; it does **not** reduce the profit itself.
- **Capped:** the credit is limited to the tax actually arising on the property income. If the credit exceeds that tax, the surplus is wasted (it does not offset salary/dividend/other income).
- Practical consequence: a landlord whose property tax is small or nil gets the credit capped at that small/nil amount — the property can be **effectively tax-neutral** even with a large interest figure. Do not present the full credit as a full offset without checking the cap.
- Higher-rate taxpayers: the credit is still 20% (no extra relief at 40%/45%), so the interest "cost" is effectively higher for them — worth noting, but the calculation above is unchanged.

## Interest element vs payment — three cases

| Case | How to get the interest |
|---|---|
| **Interest-only** | Every payment IS interest. Sum the payments. Trivial. |
| **Capital-repayment** | Each payment = part-interest + part-capital. Get the lender's **payment breakdown / interest statement** (online banking → mortgage → statements → payment breakdown, or a year-end interest statement). Only the interest portion qualifies. |
| **Mid-year remortgage** | Interest splits over **two lenders** (old + new) within one tax year. Find each lender's DD reference in the statement, identify the months each ran, and sum each one's interest over its active months. The old loan may have been refinanced into a brand-new reference. |

The tax year is 6 Apr → 5 Apr, so a loan that closed 1 Nov 2025 and a new one opening 1 Dec 2025 are BOTH in the same 2025/26 year — count the old lender for Apr–Nov and the new lender for Dec–Apr.

## Cash basis

- Applies when **total property income is under £150,000** (check the user's level; most individuals qualify).
- Rent is income **when received** (cash date, not the contractual month) — a payment on 16 Jun for June is June's rent.
- Expenses are deductible **when paid** (cash date).
- Consequence for P600 reconciliation: the agent may allocate rent by the contractual month; the bank shows the cash date. Small timing differences are normal and usually net to the same year.

## Vacant / empty period

- A vacant month = **£0 income**, full stop. Do not add a notional/fair rent.
- The only reason to add a notional rent is to offset a loss — a profitable year is not that case.
- Costs that **continued** during the vacancy (mortgage interest, insurance, repairs, and council tax if it was the landlord's liability while empty) remain **fully allowable** against the other months' income.

## Council tax — liability, not location

- A tenant normally pays council tax — it is **not** the landlord's cost and not deductible.
- The landlord pays (and it becomes **allowable**) only if the property is **empty** or the tenant is a **student** (or certain other statutory cases).
- Council tax on the landlord's **own home** is always personal — never deductible.
- Always ask which of these applies before classifying the DD.

## Letting-agent fees (the tricky one)

- Agent letting/management fees are **allowable** in the year paid, **including the VAT** (a non-VAT-registered landlord cannot reclaim it, so the full gross is a genuine cost).
- Agent statements commonly **net off first month's rent** that the tenant paid the agent. Reconstruct two separate lines: the **gross fee** (deductible) and **first month's rent** (income). The bank only shows the net — so the bank and the agent's own records will not reconcile until you split them.
- Commission/referral credits (a refund to the landlord, e.g. a re-let refund) are **not** rental income — note them and exclude, pending the agent's confirmation of what they were.

## Other deductible letting costs (often paid outside the bank CSV)

These routinely sit on a card statement or a different account, so the bank export alone will miss them. Ask for the invoice/statement of each; if it names the let property address it is unambiguously for the let (no let-vs-own-home question):

- **Landlord insurance** (buildings and/or contents for the let): fully deductible, **including the insurance premium tax** — a non-VAT-registered landlord can't reclaim it, so the full gross price is a genuine cost. Confirm the policy's property address and sum-insured before classifying — a same-broker personal home policy can look identical.
- **EICR (electrical inspection & repair certificate)**: required by law for landlords (renewed every 5 years). Deductible in the year paid, VAT included.
- **Gas safety certificate (CP12)**: required annually before each tenancy and at each anniversary. Deductible, VAT included.
- **Remortgage arrangement / broker fee**: deductible in the year paid (changed to deductible in 2020, unlike stamp-duty or other capital items). Often paid at completion from the solicitor or a different account — search the bank CSV first; if absent, ask rather than assume zero.
- **Repairs & maintenance** (not improvements/replacements — those are capital and not deductible): plumber, electrician, redecorating between tenancies. Deductible.

For each: record the invoice number, date, supplier, and property reference in the schedule so the P600/SA105 evidence pack is complete.

## P600 / P8P reconciliation

- The letting agent issues a **P600** (property income statement) after 5 Apr covering the year: total rent received, expenses they paid on your behalf, and the balance to you.
- Use it to **cross-check** your independently built schedule: rent received, agent fees, any rent the agent held, and deposit held.
- Reconcile line by line. Expected differences: (a) cash-date vs month-date rent timing, (b) first month's rent the agent held (in the P600, absent from your bank), (c) deposit held (a liability, not income — exclude from both). Flag any other variance to the user before the accountant switch.

## Personal allowance & rates (2025/26 reference)

- Personal allowance: £12,570 (first slice of profit is tax-free).
- Basic rate 20% to £50,270 of total income, then 40%, then 45%. The property profit stacks onto other income (salary/dividends as a company director), so the **marginal** rate on the property profit depends on total income — confirm the band before quoting a tax figure.

## Co-owned property (two or more landlords)

When a property is jointly owned (e.g. a couple) it is declared on **each** owner's own return, split in the ownership proportion — not once on a single return.

- **Confirm the exact legal share before filing.** The user's stated split (e.g. "95% my wife's") is a working assumption; the **title register** is the authority. Flag that the filing proportion must match the deeds, not just the user's memory.
- **Split every line in the same proportion** — income, each expense, AND the mortgage interest. Do not allocate expenses to one owner while giving them most of the income (that shifts the credit/PA and the tax).
- **Personal allowance is per person.** Each co-owner gets their own £12,570 against their own share of profit. A co-owner with no other income and a large share can have their entire share absorbed by PA + interest credit → net £0, while the other co-owner (with salary) pays tax on their share at their marginal rate. Compute the two returns separately; do not average the PA across the combined profit.
- **The 20% interest credit is per person too**, and each is capped at that person's own share of property tax (the surplus in each person's calculation is wasted independently).
- **Deliverable shape:** one shared evidence/accounting brief (all sources, exclusions, open items) PLUS one SA-draft page per owner. Keep the split proportion visible on every line so the accountant can re-check it.

## The final schedule (what to produce)

One page, in this order:
1. **Income** — per tenant/month, with receipt dates; total.
2. **Allowable expenses** — per category (agent fees, insurance, repairs, etc.), each with its source reference and the user's confirmation; total.
3. **Profit** — income − expenses.
4. **Mortgage interest** — per lender over its active months; total interest; the 20% credit (and the cap check).
5. **Exclusions** — every item the user confirmed as personal (own-home mortgage, own-home council tax, own-home energy, personal transfers), each with its reference.
6. **Open questions** — anything still unconfirmed (e.g. whose insurance a DD is, the exact balance paid to the agent).

Offer to export as a PDF for the accountant.
