# Vendor Web Form Submission Recipe

Browser flow for vendor contact/quote forms (Contact Form 7, Eloqua, etc.) when the organization publishes no email address.

## 0. Cookie walls
Some sites put a cookie-consent wall on marketing pages; quote/portal pages can be clean. If a banner appears, click Accept once and proceed.

## 1. Probe (before touching any field)
Single-line JS only (multi-line triple-quoted strings break in `browser_exec`):
- Fields: `[...document.querySelectorAll('form input, form select, form textarea')]` → per field: name, tag, type, `labels[0]?.textContent`, `maxLength` (0 or -1 = unlimited).
- Select options: `[...sel.options].map(o => o.textContent.trim())`.
- Hidden fields: enumerate and never fill (honeypots, tokens, CF7 `field_*` internals).
- Form action: identifies the backend (e.g. a `*.eloqua.com` POST).

## 2. Fill
Per visible field, in order: focus → set value → dispatch `input` + `change` (bubbles true) → blur → verify the reported value equals the intended value.
- Selects: find the option by visible text, set its value. Never guess by index.
- Consent/opt-in dropdowns (e.g. "Can we send you text/SMS?"): answer factually — her number is a live line that receives texts, so Yes is accurate.
- Message/comment field: one-line topic first (e.g. "Medical Malpractice / Professional Liability (Nurse Practitioner) — <practice>, <state>"), then her approved text, then her signature block.
- A False on a long field = maxLength truncation → stop; switch to the direct channel or get approval for a condensed version.

## 3. Submit
Wait ~1s for handlers, then native `form.submit()`. A real browser session passes invisible reCAPTCHA v3. If the page does not advance and shows no visible error: retry once; if still stuck, hunt for the direct channel — the organization's own topic page often publishes a rep/account-exec email (check `a[href^="mailto:"]` and Cloudflare-protected mail links; decode `data-cfemail` by first-byte XOR if needed) or a phone number.

## 4. Verify
Strongest to weakest: confirmation email to the entered address (may take minutes; the form may instead say a rep will contact her), a success marker on URL/page (e.g. `?r=success`, a thank-you panel), POST completing without a validation-error state.
- Poll the URL for a few seconds right after submit; capture the success state once.
- Do not re-navigate to re-verify (the form may reset to blank) and never re-submit.
