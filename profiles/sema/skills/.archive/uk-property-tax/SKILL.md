---
name: uk-property-tax
description: "Use when computing UK letting property tax (SA105/P600, incl. overseas property + foreign tax credits)."
category: research
---

# UK Letting Property Tax (SA105 / property income statement)

Personal (non-company) UK landlord computing a tax year's rental position from source documents. **Advisory** — the user's accountant files. The no-assumptions stance is non-negotiable: flag every judgement call and let the user confirm before it goes into the schedule.

## Standing rules (always on)

- **No assumptions** — the user has said this is important. Never silently categorise; confirm each ambiguous line (let property vs own home? landlord vs tenant's liability?) before including it.
- **Cite the evidence** — every included/excluded item carries its transaction reference, date, or document source so it can be audited.
- **Reconcile, don't trust one source** — cross-check the bank statement, the letting-agent P600/P8P, and any agent invoices. If the agent passes through first month's rent, the bank and the P600 will differ by exactly that amount — expected, not an error.
- **Tax year = 6 Apr → 5 Apr following.** Cash basis (rent when received, expense when paid) applies if total property income is under £150,000 — confirm the user's level.

## Workflow

1. **Get the source** — bank transaction history (CSV) for the full year, the letting-agent P600/P8P (arrives after 5 Apr), and any letting-agent invoices/statements. Process files per the `secure-doc-processing` skill (encrypt at rest, decrypt to ephemeral temp, extract, delete plaintext).
2. **Categorise every transaction** into letting property / own-home-personal / bank-admin. Use reference wording and amounts, but **confirm each bucket with the user** — a mortgage DD, council tax, and energy can each be the let property or the own home. Keep a running exclusions list the user signs off.
3. **Rental income** — sum rent actually received in the year. Watch for: rent paid via the letting agent (absent from the bank statement), and first month's rent the agent held (income even if not received in cash). Vacant months = £0 — do NOT add a notional rent unless offsetting a loss (a profitable year is not that).
4. **Allowable expenses** — agent letting fees (incl. VAT, see pitfalls), landlord insurance, repairs, EICR / gas-safety certs, remortgage arrangement/broker fees, and costs that continued during any vacancy. Many of these are paid by card or from a different account and will NOT appear in the bank CSV — proactively ask the user for the invoice or statement for each and confirm it covers the let property. Every item carries its source and the user's confirmation. See `references/sa105-rules.md` §Allowable expenses.
5. **Mortgage interest** — compute the **interest** element, not the total payment. See `references/sa105-rules.md` for interest-only vs remortgage vs capital-repayment and the 20% credit mechanics. **This is a tax credit, NOT a deduction** — it does not reduce profit, it reduces the tax you owe.
6. **Overseas property income (if any)** — UK-resident landlords declare foreign rents on the same return; the foreign tax return is the source document but is NOT the UK blueprint (foreign depreciation is added back, foreign interest becomes the 20% credit, foreign tax paid becomes a credit). See `references/foreign-property.md` before quoting any figure.
7. **Compute**: profit = income − expenses; tax = (profit − personal allowance) × marginal rate, then subtract the 20% interest credit (capped at the tax arising on the property income — surplus credit does not offset other income).
8. **Produce the deliverable pack.** At minimum an SA105-ready schedule (income lines, expense lines, interest + credit, exclusions list with references, open questions). This user routinely wants it in **both PDF and Excel** and as a broader set: a *Statement of Facts* (PDF + `.xlsx`), a *transaction-detail workbook* (one sheet per source: bank lines, UK P&L, overseas T1, child benefit, pension, P60/employment, + a Read-Me/flags sheet), per-person *SA drafts* (PDF), and an *accountant brief* (PDF). Every generated artifact is stored encrypted at rest per `secure-doc-processing`. **Co-owned property** is the structural exception: split every line by ownership and produce one draft page per co-owner (see `references/sa105-rules.md` §Co-owned property), confirming the exact share against the title register before you split. **Sync rule:** a figure that appears in more than one generated deliverable lives in each generator — when any input changes (a new expense, a corrected P60, an FX rate) update **every** generator that emits it, re-render **all** affected artifacts, and re-encrypt the set. A number fixed in the PDF but not the workbook is the classic failure; the pack must be internally consistent before it reaches the accountant. Build details and the openpyxl gotchas are in `references/deliverable-pack.md`.
9. **Reconcile against the P600** when it lands (agents issue it by 5 October after year-end — set a reminder); flag any variance before the user switches accountants.

## Pitfalls (attach to the step they affect)

- **Interest-only makes interest = payment; a mid-year remortgage splits it.** If the loan was remortgaged during the year, interest is spread over **two lenders** (old + new). Find each lender's DD reference in the statement and sum each lender's interest over the months it ran. Do not assume the original lender is the only letting loan — it may have been refinanced into a new reference.
- **Capital-repayment interest ≠ the payment.** Where the loan repays capital, each payment is part-interest, part-capital. Only the interest is credit-eligible — get the lender's payment-breakdown / interest statement, not the bank transaction total.
- **Agent fee invoices are VAT-inclusive and pass through first month's rent.** The gross fee is fully deductible (VAT included — a non-VAT-registered landlord can't recover it, so it's a genuine cost). But the statement often nets off first month's rent the tenant paid the agent: that rent is **income** (add it back) and the net balance is what hit the bank. Reconstruct gross fee (deductible) and first month's rent (income) as separate lines even though the bank only shows the net.
- **"Home insurance" / "L&G" / "Aviva" DDs are ambiguous.** They can be the let property's landlord insurance (allowable) or the own home's (personal). Ask which property before classifying — on a ~£0.4k/month item that's the difference between a tax-neutral year and ~£1.6k of tax.
- **Deductible letting costs are often absent from the bank CSV.** Landlord insurance, EICR, gas-safety, repairs, and broker/arrangement fees are frequently paid by card or from another account. Never conclude "no expenses" from the bank file alone — request each invoice/statement and cross-reference the property address before classifying.
- **EICR and gas-safety certs are mandatory letting costs** (EICR every 5 years, gas cert annually). If the invoice names the let property address it is unambiguously deductible — no let/own-home question needed.
- **Agent fee statements can have arithmetic drift** — the individual fee lines may sum a few pence off the "balance to pay". Declare the gross fee lines; don't chase the drift (it does not change the return).
- **Council tax follows liability, not location.** A tenant normally pays it (not your cost). You pay it — and it becomes allowable — only if the property is empty or the tenant is a student. If it's your own home, it's personal. Ask.
- **Never present a figure as final before the user confirms the two big inputs:** which items are the let property, and the exact interest figure. Get both, then the number is solid.
- **Mark estimated expense lines "est" and reconcile to actuals before filing.** A re-let's prep work (paint, repairs, cleaning, garden) is deductible, but the user must be asked what they actually paid; round placeholders are a working aid only and a query-risk if filed as-is.
- **Cash basis follows the payment date, not the work date.** Repairs done during a vacancy but paid in a later year belong in the year of payment — ask when it was paid, not just when it was done, before choosing the tax year.
- **An insurance policy statement that names the let property settles its deductibility.** The ambiguous monthly "home insurance" DDs in the bank file stay ambiguous until the user produces the policy; the document is the proof, not the DD reference.

## References

- `references/sa105-rules.md` — the 20% interest-credit mechanics, cash basis, empty-period, council-tax, agent-fee and P600 reconciliation rules, and the final schedule layout.
- `references/foreign-property.md` — overseas (non-UK) letting: foreign-return decoding (Canada s.216), UK adjustment table, FX conversion, foreign tax credit, and the accountant-review gate.
- `references/deliverable-pack.md` — building and keeping this user's multi-format pack (Statement of Facts PDF+XLSX, transaction workbook, SA drafts, brief) in sync; openpyxl build gotchas and the verification double-count trap.
