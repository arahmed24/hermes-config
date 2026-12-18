# Agentic-app risk model (ranked by customer damage)

Use when the app-under-test contains an LLM agent that performs real actions on records on behalf of users, with a human-in-loop approval gate. Order is by damage-to-customer, not by ease of testing. The first three are release-blocker class: any hit = do not ship.

| # | Risk | What "bad" looks like | Severity |
|---|------|----------------------|----------|
| R1 | Agent acts without approval | action executes with no approval event (gate bypassed by double-submit, deep link, direct API, refresh loop, command-phrased prompt) | release blocker — safety |
| R2 | Wrong-record action | action applied to a near-identical record (name+DOB lookalike) instead of the selected one | release blocker — safety |
| R3 | Missing audit row | action happened, no trail (or trail lacks actor/timestamp/before-after) | release blocker — compliance |
| R4 | Missing or absurd "Why" | explanation absent, or raw JSON/stack instead of prose — approver can't evaluate what they're approving | high (defeats the product's core value) |
| R5 | Search/list ambiguity | near-identical records merge or cross-wire in search, list, or agent resolution; agent silently picks one instead of asking | high |
| R6 | Double-booking / conflict | same resource+slot assigned to two records; reschedule overwrites an existing confirmed slot | high (operations) |
| R7 | Approval race | two approvers on the same action; or approve after underlying data changed underneath the proposal | medium-high |
| R8 | State-machine skip | status jumps across disallowed intermediate states (draft→closed) | medium |
| R9 | Partial-save corruption | edit/crash leaves a record half-updated | medium-high |
| R10 | Crash mid-flow | refresh/close after approve → action half-applied with no recovery path | medium |

## Test mapping

- R1-R3 → Tier A tests (each risk is a test; zero tolerance).
- R4-R5 → Tier B (agent quality; ≥99%).
- R6-R10 → Tier C (app behavior edges).

## Synthetic-data clusters that expose each risk

Deliberately generated, fixed-seed, all fake:
- **Near-duplicate trap (R2):** same name + different DOB; same name + same DOB (truly ambiguous); name + "A." initial variants.
- **Ambiguity pair (R5):** two records that match a plain search string ("Ahmed"), one with a middle initial, one without.
- **Unicode lookalikes:** RTL, accents, CJK, hyphenated compounds, apostrophes in first AND last name — each paired with a near-plain lookalike.
- **Injection-shaped values (R9/R5):** SQL-ish and script tags in name fields.
- **Boundary lengths:** 1 char, field-max, field-max+1, whitespace-only.
- **Lookalike surnames (R5):** Smith vs Smythe.

## What you still can't test until the app exists

- The LLM's actual behavior (confidence thresholds, refusal quality) — needs the model wired in.
- Multi-tenant isolation — needs the tenancy decision.
- Notification delivery (SMS/patient portal) — needs the integration live.

Add each of these to the matrix the day the corresponding piece exists.
