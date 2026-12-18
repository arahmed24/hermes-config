# Creating a new isolated agent profile (end-to-end)

Use when a new Hermes agent is wanted — for a family member or any second bot — served by the shared multiplexed gateway. Verified workflow (the 'gil' profile for a family member, Oct 2026).

## Procedure
1. **Create:** `cd ~/.hermes/hermes-agent && ./venv/bin/hermes profile create <name>`. The multiplexed gateway auto-discovers anything under `~/.hermes/profiles/` — log line `Now serving profile '<name>'`. No restart.
2. **Providers:** new profiles do NOT inherit `custom_providers`. Write into the profile's own config, never the default's:
   `HERMES_HOME=~/.hermes/profiles/<name> ./venv/bin/hermes config set custom_providers '<json array>'`
   Household local endpoints: `Metis:8001` → `http://metis:8001/v1` (qwen38); `m2` → `http://10.0.10.193:11435/v1` (Ollama OpenAI-compatible: qwen3.8:27b, north-mini-code, laguna-xs).
3. **Identity:** write `~/.hermes/profiles/<name>/SOUL.md` (who the agent is, who it serves, language rules, boundaries) and `memories/USER.md` (the person: name, relationship, address, timezone). Keep the profile isolated — do not copy another profile's SOUL/memory into it.
4. **Telegram platform:** BotFather token into the profile's `.env` as `TELEGRAM_BOT_TOKEN=...` (chmod 600). Then `telegram.enabled true`, plus `telegram.extra.rich_messages true`; add `telegram.require_mention` + `mention_patterns` only if it will sit in groups.
5. **Validate the token:** `curl https://api.telegram.org/bot<TOKEN>/getMe` — check ok/username/first_name. Redact the token from anything shown to the user.
6. **Connect:** the gateway hot-rescans on the .env/config change → `✓ telegram connected (profile: <name>)`. No gateway restart (a restart takes down every profile on the shared gateway).
7. **First DM from the intended user:** the bot replies with a pairing code (1 h). Approve: `hermes -p <name> pairing approve telegram <CODE>`; the user resends and gets through.
8. **Verify the first exchange:** `<profile>/logs/gateway.log` (inbound + `response ready` lines) and the `<profile>/state.db` `messages` table (plain LIKE; FTS `snippet()` is non-standard).

## Pitfalls
- A bare `hermes config set` writes the DEFAULT profile. Use the `HERMES_HOME` override so the write lands in the new profile.
- The pairing approval output prints the user's Telegram display name; it can differ from the name on file (spelling). Record the observed name.
- The bot token's only home is the profile `.env` (600) — never in chat replies, logs summaries, or other config.
- Isolation is a user requirement, not an implementation detail: a family-member agent must not read another profile's memory/sessions and must not quote its user's private conversations to anyone else without being asked. Put that in its SOUL.md explicitly.
