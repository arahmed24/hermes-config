---
name: meritain-fsa-receipts
description: "Use when Daiane asks to submit an FSA receipt on Meritain."
version: 1.4.0
author: Gil
license: MIT
metadata:
  hermes:
    tags: [meritain, fsa, claims, browser, vault]
---

# Meritain FSA / claim submission

## When to Use

When Daiane sends a receipt (photo/PDF) and asks to submit it to her Meritain FSA, or asks about her FSA balance/claims. Also when she asks for anything on account.meritain.com / connect.meritain.com.

Daiane's FSA is with Meritain Health. She (or Asif, her dependent on the same plan) sends a receipt and Gil submits it. Portal: connect.meritain.com (ADFS SSO via fs.meritain.com).

## Login flow (the hard part — follow exactly)
1. `new_tab("https://account.meritain.com/")`; `fill_input('#UserName', 'amenodaiane@gmail.com')`; submit with `js("document.querySelector('#loginbase').submit()")` — CDP clicks on `#btnLogin` (form id `loginbase`) routinely do nothing on this page; the native submit is the reliable path.
2. Wait ~5s. The page arrives at ADFS: `https://fs.meritain.com/adfs/ls/...` with `#loginForm`, fields `#userNameInput` + `#passwordInput`, and span `#submitButton`. (Two login forms exist across the flow — the ADFS one is the one that matters.)
3. `browser_vault fill` the Meritain handle (label "Meritain FSA", origin `https://fs.meritain.com`; re-run `COLUMNS=250 hermes vault list` in the terminal to get the current handle — it changes when the login is re-added).
4. **Wait ≥2.5s for the page JS** (the form's action gains a `client-request-id` via JS; submitting before it lands POSTs a stale action and the server answers with a "JavaScript required" page).
5. Submit with `js("document.querySelector('#loginForm').submit()")` — CDP `Input.dispatchMouseEvent` on ADFS pages routinely hits the harness's 5s IPC timeout; a native form submit from `js()` fires the real browser navigation (Chrome's sec-* headers are what pass the bot gate).
6. Errors:
   - "You entered an invalid username or password" → the stored password is likely a blind-typing typo (getpass is hidden). Check length with the vault length check below, then have Daiane re-run the vault wizard. Never retry blindly more than twice — the site locks accounts after a few bad attempts.
   - Success lands on `https://connect.meritain.com/Account/verify` (new-device OTP) → then the target page ("Welcome! Daiane Resende").
   - **Device trust is per browser fingerprint:** after one successful OTP in a given browser, later logins in THAT browser skip `/Account/verify`; a different client (e.g. the HTTP flow's token) asks again. If no verify page appears, proceed; don't look for a form that isn't there.
   - **Current state (2026-10-28):** the browser-use Chrome profile on this Mac was trusted once (OTP → logout → re-login went straight to Home), BUT a later fresh tab was asked for OTP again — device trust appears short-lived / per-browser-run. Plan for an MFA step on every login; it's now a ~1-min automated step (SMS → GV → her Gmail), not a blocker. The new password (changed 2026-10-28) is in the vault (1 item, `https://fs.meritain.com`).
   - The connect.meritain.com session is fragile: a direct `goto_url` to a portal page can bounce back to login. Re-login is cheap (vault) — prefer a fresh login over poking stale URLs. A bounced login carries the target (`cru=` param on account.meritain.com, `ru=` inside the ADFS `wctx`), so completing the login lands you DIRECTLY on the intended page — bounce + login is a clean recovery path, not wasted work.

## OTP step (`/Account/verify`)
- **HARD LIMIT — read first:** the pending MFA session dies SERVER-SIDE ~10 min after the verify page loads (the page then self-destructs to about:blank). Client-side keepalive — synthetic mousemove/scroll, even a page-internal setInterval — keeps the client watchdog quiet but does NOT extend the server session. The whole OTP must fit inside that window. Mechanism, timing numbers, and the email-polling loop: `references/mfa-session-limits.md`.
- **Channel choice (as of 2026-10-28 — fully automated):** the phone on file at Meritain is Daiane's **Google Voice number (732) 707-5599** — SMS to it is forwarded to her Gmail as a Google Voice mail: from `Google Voice <voice-noreply@google.com>`, subject `New text message from 41368` (Aetna's short code), body `Your authorization code for Meritain Health is XXXXXX`. So the default flow is **SMS + automatic read**: pick `#mfa1` (text) → generate → poll her Gmail (terminal, himalaya) for the new GV/Aetna message → extract `\d{6}` → type it in. No human relay, lands in seconds-to-a-minute. (Old phone …1284 replaced; if MFA ever asks for a number that doesn't match GV, the portal phone may have been changed again — re-check with her.) Human-relay fallback (only if GV forwarding breaks): she texts the digits over Telegram. EMAIL channel: Aetna mail arrives 1–13 min — coin flip inside the session window; last resort. A fresh login resets the per-session counters (max 2 new codes, 3 entry attempts) if a session locks.
Single-page wizard, two forms: `BFPForm` (channel radios `#mfa0`=email / `#mfa1`=text) and `validateOTPForm` (code field `#digit-1` type=password + "Continue" / "Get New Code" buttons). The generate button's appearance varies: 10/28 layout had a visible `input[type=button].btnGenerateOTP` "Continue"; the 2026-11-09 layout has `btnGenerateOTP` HIDDEN and the visible button is `#BFPForm input.btnContinue` (type=submit). Check which is visible (`offsetParent !== null`) and click that.
- **Every BFPForm submission sends a NEW code and invalidates prior ones.** Don't submit it more than needed. Limits: 3 entry attempts, 2 new codes, then temporary lock.
- Correct sequence: (1) check the channel radio — `r.checked = true; r.dispatchEvent(new Event('change', {bubbles: true}))` — synthetic events work on a FRESH page (a degraded/stale page's view-model stops responding; CDP mouse clicks time out there anyway); (2) `.click()` the VISIBLE generate button (2026-11-09 layout: `#BFPForm input.btnContinue`) — success = the form flips to code entry (`#validateOTPForm` visible, `#digit-1` type=password); (3) get the NEWEST code — **SMS (default, automated):** the code text lands in her Gmail via Google Voice; from the terminal: `timeout 25 himalaya --account daiane envelope list --page-size 8` and look for a message from `Google Voice <voice-noreply@google.com>` whose subject is `New text message from 41368` (or sender contains `41368`/`Aetna`) newer than the pre-GenerateOTP baseline — then `message read <id>` and extract via `\d{6}` from the line `Your authorization code for Meritain Health is NNNNNN`; **EMAIL (fallback):** Aetna mails with subject "Here's the website verification code you requested. intended for amenodaiane@gmail.com."; **human fallback:** Daiane texts the digits over Telegram; (4) `document.querySelector('#digit-1').focus()` then CDP `Input.insertText` with the code; (5) click the visible "Continue" that is inside `validateOTPForm`.
- PITFALL: multiple "Continue" controls exist (BFPForm's hidden `input[type=submit]`, validateOTPForm's button, dialog OK/Cancel/Get New Code). Always filter `offsetParent !== null` and by closest form. A synthetic `.click()` on BFPForm's hidden input silently re-submits channel selection (this is how a code got wasted before) — never do it.
- The "Please try again later or call Customer Service…" dialog is a template, usually `display:none` — ignore when hidden.

## Claim form (`/Member/MemberClaim/SubmitClaim`) — verified for General Medicine
Both stages are Knockout MVVM pages. On a **fresh** page (just after login / the Go button) `.value` + a synthetic `change`/`input` event on the selects and a synthetic `.click()` on the buttons work fine — verified end-to-end 2026-10-28 (full General Medicine claim submitted this way). A **stale/degraded** page is the one that navigates to `about:blank` on synthetic events — if that happens, redo the login and refill; never try to resurrect a dead tab.

**Stage 1 — selection page**
- `#PatientDepNo` options: `''`, `DAIANE RESENDE XX-XX-XXXX`, `ASIF AHMED XX-XX-XXXX` — confirm with Daiane who the expense is for BEFORE choosing.
- `#ClaimFormTypes` options: `General Medicine`, `COVID-19 Pop-Up Test Reimbursement` (read the live options at submission time — more may appear for other expense kinds).
- Trusted-click `#ClaimFormTypesGo` (the "Select" button; it submits form `frmSubmitClaim`) to load the claim form. **2026-11-09:** after any earlier partial save the page frequently renders as ONE combined `frmSubmitClaim` containing the stage-1 selects AND all stage-2 fields together — if all ~20 field ids are present, skip the Go click and fill in place, then submit natively (that exact submission was accepted). A RAW `form.submit()` of a stage-1-ONLY page POSTs a partial model and lands on `/Error/Index` (generic error, no details) — don't chase it; get to the combined form and submit that.

**Stage 2 — the General Medicine form**
- `HasOtherCoverage` radios: `#HasOtherCoverage_Yes` / `#HasOtherCoverage_No`
- `IsInjuryOrIllness` radios: `#CauseIsInjury` / `#CauseIsIllness` ("Illness or Other Care")
- `HasDetailedInvoice` radios: `#HasDetailedInvoice_Yes` / `#HasDetailedInvoice_No`
- `#Signature` (text — type the member's full name), `#SubmissionDate` (pre-filled with today's MM/DD/YYYY — leave it)
- `#InjuryOrIllnessDescription` (text — e.g. `Prescription` when cause = Illness)
- `WasPatientHospitalized` radios: `#PatientWasHospitalized` / `#PatientWasNotHospitalized`
- The `Services0_*` row: `#Services0_ServiceDateFrom` / `#Services0_ServiceDateTo` (MM/DD/YYYY — the receipt date), `#Services0_ServicesRendered` (e.g. `Prescription medication (CVS Pharmacy, RX #0720000)`), `#Services0_Charges` (e.g. `35.00`, 2 dp), `#Services0_PlaceOfService` — fixed options: 11-Physician's Office, 12-Patient's Home, 21-Inpatient Hospital, 22-Outpatient Hospital, 23-Emergency Room, 81-Independent Laboratory — **there is no pharmacy option**; use `11-Physician's Office` for a retail-pharmacy RX. (2026-11-09: the display text has NO number prefix — "Physician's Office" — but the values are still `11-Physician's Office` etc.; match by text and verify with `.selectedOptions[0]`.) `#Services0_Charges` auto-formats to `$ 35.00`. `#Services0_DiagnosisCode` and `#DiagnosisCode0` are optional (leave empty for a simple RX).
- Documents: `#claimSupportingFile0` (supporting docs) and `#claimPaymentSupportingFile0` (proof of payment); both `accept="image/*,.heic,.heif,application/pdf"` and hidden until a file lands in them (the payment section appears once a file is set). One pharmacy receipt serves both — it is both the itemization and the FSA payment proof (CVS receipts show the FSA-eligible item, the FSA card last-4, and an APPROVED#).
- Typical answers for a pharmacy RX paid by FSA card: Other=No, Cause=Illness, DetailedInvoice=No.

**Clicking small controls:** a trusted CDP click on an element scrolled OUT of the viewport silently does nothing (y beyond viewport height is a miss). Always `el.scrollIntoView({block:'center'})` first. For radios, click the wrapping `<label class="subrogation-label">` — the 13px input alone is fiddly and the label is the real target.

**Uploading files (CDP):** the harness `cdp('DOM.getDocument')` returns the raw object — the document node is `res['root']['nodeId']`. Then `cdp('DOM.querySelector', nodeId=docRoot, selector='#claimSupportingFile0')` → its `nodeId` → `cdp('DOM.setFileInputFiles', files=[<absolute path>], nodeId=...)`. Works on hidden inputs; verify with `input.files` afterward. The receipt image from Telegram lives under the profile's `cache/documents/native-inputs/` — use that path directly.

**Submit (verified 2026-10-28):** this is a real reimbursement claim — show Daiane the full summary (patient, claim type, cause, date, amount, attachments) and get her explicit "yes" first. Then the native submit: `js("document.querySelector('form#frmSubmitClaim').submit()")` — a multipart POST to `/Member/MemberClaim/SubmitClaimPost` — which lands on `/Member/MemberClaim/SubmitClaimConfirmation` with the text "We've received your claim for services and will begin processing it soon" plus a confirmation-email note. The confirmation page shows NO claim number: check the new claim in the `/Member/MemberClaim/ClaimSummary` list before telling her it's done — but as of 2026-11-09 that list LAGS (minutes to hours; a fresh claim was not listed right after submission while the confirmation page + email were instant). The authoritative success receipts are the confirmation page and the `noreply@meritain.com` "New Claim Submission" email (arrives ~1 min; it contains no claim number either). If the list doesn't show it after a couple of reloads, report success on confirmation-page + email and say the list updates when processing starts. If it re-renders with validation errors, read the error text and fix + resubmit.

Useful pages: FSA balance `/Member/MemberPlanSummary/FlexCDHPSummary`; claims list `/Member/MemberClaim/ClaimSummary`; ID cards `/Member/Benefits/IdCard`; logout `/account/Logout`.

## HTTP (no-browser) fallback — opportunistic, WAF-gated (NOT the default path)
The F5 WAF TLS-fingerprints non-browser clients and rejection is INTERMITTENT (same day, same code: bridge POST accepted, then later bounced to the public login page; ADFS POST flips between "JavaScript required" and a silently re-served login page). The BROWSER is the reliable ADFS channel — default to it. Only attempt HTTP as a salvage when the browser session is dead:
0. Capture a fresh SAML token from the browser: `cdp('Page.enable')` + `cdp('Page.addScriptToEvaluateOnNewDocument', source="const _st=window.setTimeout.bind(window); window.setTimeout=function(cb,d){ if (typeof cb==='string' && cb.indexOf('document.forms[0].submit')!==-1) return 0; return _st(cb,d); };")` — this blocks ONLY the Working page's auto-submit (`window.setTimeout('document.forms[0].submit()', 0)`) and leaves every other timer (session heartbeat etc.) untouched. Complete the ADFS login, read `wa`/`wresult`/`wctx` from the frozen form's inputs, and submit the bridge yourself with `document.forms[0].submit()` (or hand the fields to urllib). The token is single-use with a 1h lifetime.
1. (urllib only) GET `account.meritain.com/` → POST `UserName` to `/Portal/MeritainLogin` → ADFS `loginForm` page (the form `action` already contains the server-embedded `client-request-id` — use it as-is).
1. GET `account.meritain.com/` → POST `UserName` to `/Portal/MeritainLogin` → ADFS `loginForm` page (the form `action` already contains the server-embedded `client-request-id` — use it as-is).
2. POST the ADFS form (fields from the page + password from vault) with headers **`Origin: https://fs.meritain.com`** and `Referer: <action url>` — missing Origin → "JavaScript required" page. Success returns the `hiddenform` "Working..." page.
3. POST the hiddenform (fields incl. `wresult`) to its action (`connect.meritain.com`) — urllib only. If it bounces to the public `account.meritain.com` login page, the WAF is blocking this client right now — don't hammer it; go back to the browser.
4. Landing: `/Account/BrowserFingerPrint` (fingerprint gate) → POST `BrowserFingerPrint=<token>` (base64 JSON, canvas hash; generate once in a real browser: eval `bfpFingerprintHelper.js`, call `generateFingerprintToken()`; token is reusable across sessions on the same machine — it lives in workspace `fp_token.b64`) → `/Account/verify` MFA page; or `/Account/verify` directly; or Home if the device is already trusted.
5. MFA over its JSON API (all with `Authorization: Bearer <token>` + `Browser_Date: <RFC2822>` + `X-Requested-With: XMLHttpRequest` + `__RequestVerificationToken` header from the page): POST `/Account/GetToken` (body `__RequestVerificationToken=...`) → JWT; GET `/api/Account/GetUserEmail`; POST `/api/Account/GenerateOTP` `{DeliveryType:"Account",DeliveryData:<email>}` → `OtpSessionKey`; read the 6-digit code from her Gmail (himalaya, sender Aetna); POST `/api/Account/ValidateOTP` `{IdentityCode, OtpSessionKey}`; POST `/Account/EnrollBFP` `{BrowserFingerPrint}` to keep the device trusted (enrollment is per fingerprint token — a fresh login may land on Home with no OTP once its token is enrolled).
6. **Sessions die after ~45 min idle** (server-side; ASP.NET session + HcFedAuth token). Do login → claim in ONE script, back to back. Master script pattern: `meritain_claim_final.py` in the browser-use workspace (login + multipart claim in one process).

**Claim POST (General Medicine) — the server expects a plain multipart POST to `/Member/MemberClaim/SubmitClaimPost`** (NOT ajax; that's what the page's native Submit does). Fields: `__RequestVerificationToken` (from the SubmitClaim page), `PatientDepNo` (full option text, e.g. `DAIANE RESENDE (03/22/1984)`), `ClaimFormTypes` = `General Medicine`, `IsInjuryOrIllness` = `Illness`, `InjuryOrIllnessDescription`, `WasPatientHospitalized` = `No`, `HasOtherCoverage` = `No`, `HasDetailedInvoice` = `No`, `Services0_ServiceDateFrom/To` = `MM/DD/YYYY`, `Services0_ServicesRendered`, `Services0_Charges` = `35.00` (2dp), `Services0_PlaceOfService` (use the server-selected option, e.g. `11-Physician's Office`), `PayProvider` = `Pay Provider`, `AuthoriseAgree` = `Pay Provider`, `Signature` (member full name), `SubmissionDate` = today `MM/DD/YYYY`, plus **two file parts both named `files`** (supporting doc + proof of payment; one receipt jpg serves both). Headers: `Referer: connect.meritain.com/Member/MemberClaim/SubmitClaim`, `Origin: https://connect.meritain.com`. Then GET `/Member/MemberClaim/ClaimSummary` and confirm the new claim is listed BEFORE telling her it's done. If the POST re-renders with validation errors, read the error text in the response and re-POST.

## Tool quirks on this stack
- `cdp('DOM.getBoxModel')` returns `{model: {content: [8 numbers], padding, border, margin, width, height}}` — a dict; click the CENTER of the `content` box.
- `browser_exec` calls hard-timeout around 420s — chain short calls for longer waits; run independent waits (e.g. himalaya polling) in the terminal in parallel instead of inside the browser call.
- Vault resolution in a child python needs `HERMES_HOME=/Users/openclaw/.hermes/profiles/gil` set explicitly — any other value silently yields an empty vault (0 login items) and a cryptic IndexError.
- `himalaya` lives at /opt/homebrew/bin — it is NOT on browser_exec's PATH; call it from the terminal only.
- **2026-11-09: a mid-claim tab can die outright** (next call lands on `about:blank` or `account.meritain.com/?cru=...`) after a CDP `Input.dispatchMouseEvent` timeout. Recovery = full re-login (a second MFA the same evening is normal — trust is per browser run; both codes that day arrived in under a minute). After re-login, re-navigate to SubmitClaim — the server keeps partial view state (claim type survived; patient reset).

## Vault maintenance (password changed / lost)
The vault lives under the gil profile home; my terminal already has `HERMES_HOME=/Users/openclaw/.hermes/profiles/gil`.
- `COLUMNS=250 hermes vault list` — handle/label/identifier/origin (passwords never shown).
- `hermes vault rm <handle>`, then have Daiane run in a Terminal window on Asif's Mac:
  `HERMES_HOME=/Users/openclaw/.hermes/profiles/gil /Users/openclaw/.hermes/hermes-agent/.hermes/bin/hermes vault add --kind login`
  → Label `Meritain FSA`; Site origin `https://fs.meritain.com`; Identifier type: Enter (email); Email `amenodaiane@gmail.com`; Password: paste with ⌘V (hidden); Authenticator key: Enter to skip.
  The wizard's Label prompt is where people paste the wrong thing — the command line is NOT the label.
- Password length check (value never enters the conversation):
  ```
  /Users/openclaw/.hermes/hermes-agent/venv/bin/python - <<'EOF'
  import sys; sys.path.insert(0, "/Users/openclaw/.hermes/hermes-agent")
  from agent.vault_store import get_vault_store
  s = get_vault_store()
  for m in s.list_items():
      if m.kind == "login":
          p = s.resolve_secret(m.id).get("password", "")
          print(m.id, "len=", len(p), "lead_ws=", p != p.lstrip(), "trail_ws=", p != p.rstrip())
  EOF
  ```
- The in-page `browser_vault save_login` masked prompt is unavailable in Telegram sessions (`prompt_unavailable`) — the Terminal wizard above is the way.
