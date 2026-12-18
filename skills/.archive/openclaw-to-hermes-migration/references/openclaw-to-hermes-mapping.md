# OpenClaw → Hermes mapping

Key-by-key. OpenClaw values are read from `~/.openclaw/openclaw.json`; Hermes values go in `~/.hermes/config.yaml` (settings) and `~/.hermes/.env` (secrets/tokens).

## Telegram

OpenClaw `channels.telegram` → Hermes `telegram:` + `.env`:

| OpenClaw | Hermes | Notes |
|---|---|---|
| `channels.telegram.botToken` | `TELEGRAM_BOT_TOKEN` in `.env` | same token; only ONE poller at a time (legacy gateway must be off) |
| `channels.telegram.enabled` | `telegram.enabled: true` | |
| `channels.telegram.dmPolicy: pairing` | Hermes default `pair` | DMs reply with a pairing code; approve via `hermes pairing approve telegram <CODE>` |
| `channels.telegram.groupPolicy: open` | default | |
| `channels.telegram.richMessages: true` | `telegram.extra.rich_messages: true` | MUST be under `extra`; top-level is ignored |
| `agents.entries.<id>.groupChat.mentionPatterns: ["@Arthur","Arthur"]` | `telegram.mention_patterns: [...]` | regex wake words; keep `@botusername` working too. Set `telegram.require_mention: true` to gate groups |
| `channels.telegram.groups.<chatId>.requireMention: true` | NO per-group key | use global `require_mention` + `telegram.extra.group_allowed_chats` / `allowed_chats` to scope which groups respond |

- Telegram bot display name = BotFather `first_name`/`username` (check with `getMe`). NOT configurable in Hermes.
- Owner: OpenClaw `commands.ownerAllowFrom: ["telegram:<id>"]` → `TELEGRAM_ALLOWED_USERS=<id>` (or pairing approval).

## iMessage

- OpenClaw: `channels.imessage` → `imsg` CLI + `~/Library/Messages/chat.db` (`dmPolicy: pairing`, `groupPolicy: open`, `includeAttachments`).
- Hermes: **BlueBubbles** macOS server (a different mechanism — not a config-key port). Install BlueBubbles, point Hermes at it, pair.

## WhatsApp

- OpenClaw: its own Baileys session (`dmPolicy: disabled`, `groupPolicy: open`).
- Hermes: a separate Baileys session under `~/.hermes/platforms/whatsapp/session`; establish with `hermes whatsapp` (QR scan). Not shared with OpenClaw's.

## Models / providers

OpenClaw `models.providers.<name>` → Hermes:

| OpenClaw provider type | Hermes target |
|---|---|
| OpenAI-compatible endpoint (`api: openai-completions`, `baseUrl`, `apiKey`) | a `custom_providers` entry: `name`, `base_url`, `model`, `api_mode: chat_completions`, `models` |
| Ollama (`api: ollama`, `baseUrl`) | `provider: ollama` with `baseUrl` |
| `agents.defaults.model.primary` + `fallbacks[]` | `model.default` + Hermes fallback providers |

## Identity & memory

| OpenClaw | Hermes |
|---|---|
| workspace `IDENTITY.md` (Name/Creature/Vibe/Emoji) + `SOUL.md` | `~/.hermes/SOUL.md` (slot #1; replaces built-in identity) — write a clean file, do not copy verbatim |
| workspace `USER.md` | `~/.hermes/memories/USER.md` |
| workspace `MEMORY.md` (+ `memory/*.md`) | `~/.hermes/memories/MEMORY.md` |
| (agent display name for CLI/desktop/Bot Mode roster) | profile `display_name` / `hermes profile rename default <Name>` (NOT the Telegram bot name) |

