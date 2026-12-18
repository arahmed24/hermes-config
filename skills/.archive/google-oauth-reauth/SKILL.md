---
name: google-oauth-reauth
description: "Use when a Google OAuth refresh token fails (invalid_grant)."
version: 0.1.0
author: agent
license: MIT
metadata:
  hermes:
    tags: [google, oauth, token, reauth, pkce, maintenance]
---

# Google OAuth Token Revival (PKCE)

Any Google API token minted via an installed-app PKCE consent flow (calendar, gmail, drive, …) dies with `invalid_grant: Token has been expired or revoked` when Google revokes the refresh grant. Diagnose WHY before re-authing, then run the one-shot human-in-the-loop exchange. The concrete instance here is the gcal token (`~/.openclaw/secrets/gcal-token.json`, client in the calendar tool's `client.json`) — the procedure is the same class for every such token.

## 1. Diagnose the cause (cheap checks first)
1. `stat` the token file's mtime. Last successful write ≥7 days old + refresh failing now ≈ the Testing-mode expiry below, not an account problem.
2. POST `client_id + client_secret + refresh_token + grant_type=refresh_token` to the client's `token_uri`. `invalid_grant … expired or revoked` = definitively dead (network errors look different — retry once before concluding).
3. Account sanity: IMAP login with the account's app password. Success ⇒ the account is healthy; the failure is OAuth-side, not a suspended account.
4. App sanity: GET the consent URL (`auth_uri` with `client_id` in the query). Normal sign-in page ⇒ app live; "unpublished app" page ⇒ the client itself must be published.
5. **The 7-day rule:** if the OAuth consent screen is in **Testing (unverified)** status, Google deterministically expires refresh tokens **7 days after issuance**. This is the usual culprit. Permanent fix is user-side: Google Cloud Console → the client's project → OAuth consent screen → **Publish App** (for a single-user personal app, basic info + adding the user suffices). Until published, expect a weekly re-auth — so pair it with a daily token-keeper cron (empty stdout = silent; dead token = ping the user a one-tap link).

## 2. Re-auth procedure (user in the loop)
1. **Pause every cron that mints auth links** before minting. A scheduled keeper run mid-tap re-mints, which overwrites the pending PKCE state file — the tapped link's code_verifier is lost and the code becomes unrecoverable; the user would have to tap again.
2. Mint the consent link (the tool's `auth-link` step prints the URL and writes the pending PKCE file holding `state` + `code_verifier`).
3. Send the user the URL; ask them to paste back the full landing line (`http://localhost/?state=…&iss=…&code=…&scope=…`). Chat channels mangle long URLs — accept a pasted copy or an attached file, and use the attached file's bytes if they differ.
4. **Before exchanging, verify the pasted `state` equals the state in the pending PKCE file.** Mismatch ⇒ the file was clobbered ⇒ don't force it; mint fresh, tell the user, and start over.
5. Exchange: POST `client_id`, `client_secret`, `code`, `grant_type=authorization_code`, `redirect_uri` (the one used at mint), and `code_verifier` (from the PKCE file) to `token_uri`. **The verifier is required even for confidential clients** whenever the auth request carried a code challenge — omitting it returns `invalid_grant: Missing code verifier`.
6. Store the response (access token, refresh token, token_uri, client id/secret, scopes) back to the token file, chmod 600, delete the PKCE file, verify with a trivial API read, then resume the keeper cron.

## Pitfalls
- Codes are single-use and expire within minutes: exchange the instant the user pastes; do no other work in between.
- Each `auth-link` mints a fresh state+verifier pair — a link and a PKCE file only pair if the file hasn't been overwritten since that link was printed. Always re-check the file's `created` timestamp and state against the pasted URL before exchanging.
- Don't mint a second link to "be safe" while the user still has the first — that is exactly what orphans the first.
- A dead *access* token (expired but refreshable) is not this class: just refresh. This skill is for dead *refresh* grants.

## Verification
- [ ] Diagnosis named the cause (7-day Testing expiry / revoke / unpublished app), not just "token is bad".
- [ ] Pending-file state matched the pasted URL before the exchange.
- [ ] Exchange response carried a fresh `refresh_token` and was stored 600.
- [ ] A trivial authenticated API read succeeds after storage.
- [ ] Keeper cron resumed; if the consent screen is still in Testing, the user has been told publishing removes the 7-day clock.
