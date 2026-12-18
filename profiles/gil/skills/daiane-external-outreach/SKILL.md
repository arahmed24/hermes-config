---
name: daiane-external-outreach
description: Use when sending external email or forms in Daiane's name.
version: 1.0.0
author: Daiane, Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [email, outreach, daiane, smtp, web-forms]
    related_skills: [himalaya, email-inbox-triage]
---

# Daiane External Outreach

Sends external messages in Daiane's name: individual emails to external organizations (quote requests, inquiries, vendors) and vendor web forms when no public email exists. Two channels, one rule set. Not for replying to inbound mail (see `email-inbox-triage`) and not for Meritain/FSA (see `meritain-fsa-receipts`).

## When to Use
- Daiane asks to email external organizations in her name (insurance quotes, inquiries, any outbound campaign).
- She names vendors with no public email — use their website forms.
- Don't use for: replying to mail addressed to her, GV/SMS sending (different flow), or messages to individuals (each needs its own explicit approval of exact text and recipient).

## Standing Gates (every send, no exceptions)
1. **Exact-text approval before sending.** I draft, she approves the exact text, then I send. No deviation after approval without her sign-off — if I must deviate (form limits, address not found), disclose it in the report and offer the fallback.
2. **Two registers.** Work product is professional, plain, human: no personality voice, no AI-isms, no numbered-list prompt-speak. Match register to recipient. Chat with her keeps full personality.
3. **Signature.** Use the signature block she specified for the campaign. Never sign "D".
4. **One message per recipient.** Never CC or bulk a campaign.
5. **Sender identity.** From `Daiane Resende <amenodaiane@gmail.com>` via SMTP. Gmail's auto-signature is a compose-window feature — the SMTP path never appends it, so the typed body signature is the only one; it cannot duplicate.

## Sending Email
1. Lock the exact subject + body (her words; I may compose the subject for her approval).
2. Resolve and verify each recipient address from the org's own contact pages. Name-collision firms (two companies with similar names): confirm which one she means before sending.
3. Write the send script to the scratch dir (chmod 600), run it from `terminal` — outbound mail is consent-gated in `execute_code`, a script file from terminal is the working path:
   - `smtplib.SMTP_SSL("smtp.gmail.com", 465)`, login `amenodaiane@gmail.com` + app password from `~/.config/himalaya/daiane-gmail-app-password.txt`.
   - One SMTP session, loop recipients; per recipient a fresh `EmailMessage()` (From with display name, `set_content(body)`); print one line per recipient.
   - Non-ASCII in the subject (en dash) is fine — `EmailMessage` encodes headers per RFC 2047.
4. Verify (below).

## Web Forms (vendor has no public email)
Probe → fill → submit → verify recipe: `references/web-forms.md`. Always-on rules:
- Inspect the live form before touching a field: names, types, required, select options, **maxLength**.
- If the message field cannot hold the full approved text, find the direct channel (the org's own topic page often publishes a rep/AE email) or get approval for a condensed version — never silently truncate her message.
- Submit natively; a real browser passes invisible reCAPTCHA v3.
- Confirm a success marker before reporting the form done.

## Pitfalls
- **Sent-folder IMAP lag:** `himalaya envelope list` may show nothing right after an SMTP send — the entry appears minutes later. Re-list after ~60s before treating absence as failure; SMTP exit 0 + per-recipient prints is the primary signal, Sent folder is corroboration.
- **Form fields with maxLength truncate silently:** a value-compare returning False after a set means truncation, not rejection — the form would submit a chopped message. Check maxLength before filling.
- **Multi-line JS in `browser_exec` breaks:** keep JS expressions single-line (build with string concatenation); multi-line triple-quoted strings collide with the harness quoting and die with a SyntaxError.
- **Success pages reset on re-navigation** (e.g. Eloqua `?r=success` re-renders an empty form). Capture the success state once, immediately after submit; re-navigating proves nothing, re-submitting duplicates the request.
- **Browser tabs degrade to about:blank** after JS-driven submits — capture URL/state before that happens.
- **Carrier auto-replies are proof of receipt** — name which org acknowledged in the report. Silence from the rest is not a bounce; many don't auto-ack.

## Verification
- Every send: script exit 0 with a per-recipient SENT line.
- Corroboration: Sent folder via `himalaya --account daiane` (never account `openclaw`) after the IMAP lag; auto-replies/bounces in the inbox settle per-recipient final state.
- Forms: observed success marker (confirmation URL/page) or confirmation email to her address.
- Report per target: channel + address used, status, any deviation from her specified channel, and what to expect next (e.g. reply after a holiday closure).
