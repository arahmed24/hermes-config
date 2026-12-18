---
name: telegram-pairing
description: Approve Telegram users for the bot pairing allowlist.
---

Manage who may talk to the Hermes Telegram bot: approving users into the per-profile allowlist, diagnosing why a user's messages never arrive, and verifying identity via the Bot API before approving.

## Key facts (verify against source if in doubt: gateway/pairing.py, gateway/run_inbound.py)

- Approval store: `~/.hermes/platforms/pairing/telegram-approved.json` (other profiles: `~/.hermes/profiles/<name>/platforms/pairing/`). Shape: flat dict `{"<numeric_user_id>": {"user_name": "...", "approved_at": <unix float>}}`.
- The gateway re-reads this file from disk on EVERY inbound message (`pairing_store.is_approved`) → edits are live immediately, no restart needed.
- Approval ≠ activation in groups: a separate mention gate still applies — group users must @mention the bot, use its first name, or reply to a bot message. Approving doesn't make the bot answer every group message.
- DM vs group for unapproved users: DM senders can self-approve (pairing code is offered when unauthorized_dm_behavior == "pair"). Group senders are silently dropped — no code, no prompt. There is no user-side path in groups; the owner must supply the numeric ID.
- Telegram user IDs pass through unnormalized (the WhatsApp JID aliasing does not apply).

## Approve a group user (the common hard path)

1. Get the user's **numeric** Telegram ID from the owner. If they only have a @username: have the user DM @userinfobot (it replies with the ID) or DM this bot directly (triggers the DM pairing flow). Do NOT try `resolveUsername` — that Bot API endpoint is unavailable to bots (404); username→ID cannot be resolved from a bot token.
2. **Verify identity before approving**: call `getChatMember` in the target chat with the numeric ID and confirm first/last name and @username match the person asked about. Report the resolved identity back — display names drift (a user logged as one name may be known by another), and an opaque ID is easy to get wrong.
3. Add the entry to the JSON (back up first — `scripts/tg_authz.py` does steps 2–3). Confirm the final file contents before replying.
4. Tell the owner: the new user must @mention the bot in the group to trigger a response.

## Bot API calls with the bot token

Token lives in the profile `.env` as `TELEGRAM_BOT_TOKEN`. Read it in a **small Python script file** and call `https://api.telegram.org/bot<TOKEN>/<method>?...` — inline shell with `$(grep ...)` token extraction gets mangled by the secret redactor (silent failure), and long inline commands with nested `$()` can trip the command-parser blocklist. Write the script, run it.

Working endpoints: `getChatMember`, `getChat`, `getUpdates`. Not available: `resolveUsername`.

`scripts/tg_authz.py` — resolve/approve/remove a user: `python3 scripts/tg_authz.py check|approve|remove <user_id> [--name <display>] [--chat <chat_id>] [--profile <name>]`. `check`/`approve` with `--chat` print the resolved group identity; approve/removal back up the JSON to `.bak` first.

## Pitfalls

- "Unauthorized user: <id> (<name>) on telegram" in `~/.hermes/logs/gateway.log` is the ONLY trace of a message that never reached the agent (the auth gate runs before mention-gating and before any session logic). Grep for it when a user reports "the bot didn't answer X" — the answer is usually "X was never on the allowlist", not a bug.
- grep on this host's logs: `gateway.log` may be binary/UTF-16 — use `grep -a`, or the match is suppressed.
- Never approve an ID sight-unseen: the name the owner gives can be stale; `getChatMember` is cheap and catches mismatches (including "that ID is actually someone else entirely").
- Approval is per-profile/bot: a user approved on one Hermes profile (or on a sibling bot's allowlist) is not approved on another — check the specific profile's `telegram-approved.json`.
- **Bot privacy mode silently drops mentions** — distinct from the allowlist: with `privacy_mode` enabled (the BotFather default, and what shows as “has no access to messages” in group info), Telegram filters inbound group messages at the API layer — even @mentions and admin messages never reach the gateway (no `Unauthorized` log line, because they never arrive). If a bot can *post* to a group but *never sees* a mention, that's this. `getMe` doesn't expose the field (`can_read_all_messages` stays `None`) — the ground truth is a BotFather screenshot/confirmation. Fix requires the user's own account: @BotFather → `/setprivacy` → bot → **Disabled**. There is no Bot API endpoint to change it; never claim it's fixed from a `getMe` read.
