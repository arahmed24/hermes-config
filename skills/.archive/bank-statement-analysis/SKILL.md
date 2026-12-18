---
name: bank-statement-analysis
description: Use when analyzing bank or card transaction CSV exports.
---

# Bank & card CSV analysis

Use when the user sends a transaction export (bank activity CSV or card-statement CSV) and asks how much came in / was spent / where the money went.

## Steps
1. The file lands in `~/.hermes/cache/documents/`. Read the first ~15 rows first: exports can contain **multiple account sections** — each has its own header row plus an account-name row (name + masked number, e.g. "ASIF R AHMED / AMERICAN EXPRESS"). Split rows by section before totaling; one file can hold several cards/accounts.
2. Parse dates ISO (`YYYY-MM-DD`) first, then `MM/DD/YYYY`, and strip prefixes like "PENDING - " — otherwise most rows land in an unparseable bucket and totals are silently wrong.
3. **Verify the sign convention before summing**: inspect a known payment/credit row. Conventions differ between banks and card issuers (Amex statement CSV: positive = charge, negative = payment/credit). Card "AUTOPAY PAYMENT" lines are credits INTO the card, not spending — excluding them matters because the same outflow already appears in the bank CSV; double-counting inflates "spending" by the whole card total.
4. Multi-holder cards: descriptions start `HOLDER NAME / MERCHANT / ...` — split on the leading holder name and report per holder when more than one exists.
5. Categories: use the CSV's own Category column when present (card statement exports have one); bank CSVs need manual merchant mapping (card payments, transfers, Zelle/Wise/PayPal, taxes, loan, rent, other).
6. Report shape for this user: totals in/out/net, outflow table by category with %, top merchants, monthly trend, and one pointed flag on the largest unusual line item. Label whether it's business or personal — his main checking account is business/operating (Zelle client income, ACH, cash deposits).

## Pitfalls
- Always anchor the sign convention on a known payment row before summing — it is not consistent across issuers.
- A card payment appears in both the bank CSV (outflow) and the card CSV (credit) — count it exactly once; the bank CSV says *where money moved*, the card CSV says *what it bought*.
- A bank CSV alone cannot answer "what did I buy on the card" — the card statement CSV is the only acquisition path (Plaid does not support Amex transactions; the Amex developer API is enterprise-only). Tell the user to export from the card site (Statements & History → download transactions) rather than attempting a credential login.
