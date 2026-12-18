---
name: telegram-inbound-diagnosis
description: Use when a Telegram group message isn't reaching the bot.
---

# Telegram inbound diagnosis

Use when: "is this group configured properly?" / "are you seeing her messages?" / "the bot isn't replying in the group."

## Three gates, in order
1. **Bot is in the group** — member/admin status (visible in the group's members panel; admin badge = group-admin rights).
2. **BotFather privacy mode** — the Bot API does NOT expose it: `getMe` returns `can_read_all_messages: None` always, so the API cannot answer this. BotFather `/setprivacy` (Enable/Disable) is the only authoritative source. With privacy ON the bot receives only @mentions, commands, and replies to its own messages — in practice even some @mentions were dropped. If the user shows a BotFather "Success! The new status is: DISABLED" screenshot, treat that as the verified state.
3. **Hermes config gate** — `~/.hermes/config.yaml` → `telegram:`: `require_mention: true` plus `mention_patterns` (e.g. `@Arthur48bot`, `(?i)\bArthur\b`). Even with BotFather privacy disabled, only messages matching a mention pattern trigger a turn. Seeing-all + reply-only-on-mention is the intended combination.

## Verify what actually arrived (state.db forensics)
DB: `~/.hermes/state.db`.
- `sessions` table: `session_key, chat_id, display_name, thread_id, last_active` (TEXT timestamp). Forum topics: `session_key` encodes the group chat id, `thread_id` = topic id (General = "1").
- `messages` table: `id, session_id, role, content, timestamp` (unix epoch). **No chat_id/display_name columns** — join `messages.session_id = sessions.session_key`; the sender's display name lives in the JSON `display_metadata` blob.
- Query "did user X's message reach the bot?": `SELECT role, datetime(timestamp,'unixepoch') FROM messages m JOIN sessions s ON m.session_id=s.session_key WHERE s.chat_id='<chat>' AND s.thread_id='<topic>' AND m.role='user'`. Absence = filtered upstream (BotFather privacy or mention gate), not a bug.

## Reply-quote context (how a quoted message reaches the bot)
- A reply that matches the mention gate passes it, and the adapter auto-injects the quoted message into the turn as `[Replying to: "..."]` — Telegram native partial quote first, then full text/caption, then the sent-message index. So "reply to her message and mention the bot" delivers her original text with NO config change; prefer telling the user this over changing config.
- Making someone a regular mention-free participant is a per-chat mention-gating config change — inspect the config options before promising it.

## Pitfalls
- Don't report `can_read_all_messages: None` from getMe as evidence privacy mode is on/off — that field is never populated by the API.
- Don't declare a message "never arrived" before checking state.db — the two failure points (BotFather vs config gate) have different fixes and different user actions.
- The message in question may predate the fix (privacy disabled later); distinguish "never arrived" from "arrived before the fix".
