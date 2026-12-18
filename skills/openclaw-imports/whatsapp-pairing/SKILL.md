---
name: whatsapp-pairing
description: "Hermes WhatsApp bridge: QR pairing and ad-hoc sends."
version: 1.0.0
author: Arthur
metadata:
  hermes:
    tags: [whatsapp, pairing, baileys, gateway]
---

# WhatsApp (Baileys bridge) — pairing & sending

Working state (2026-09-06): 614 bot number (16148172771) paired in bot mode; DMs = allowlist (owner's number only), groups open + mention-gated. Two-way verified. Note: the startup checker REFUSES to boot if any policy is "open" without the platform's *_ALLOW_ALL_USERS=true — but for WhatsApp that flag only matters on the group path (DM gating stays allowlist), so set it true anyway. Do NOT copy OpenClaw's dmPolicy:disabled verbatim — its agent lived in a group, but if the user DMs the bot 1:1, disabled = silent drop of every message. Session: `~/.hermes/whatsapp/session/`. Live bridge: `127.0.0.1:3000` (spawned by the gateway when the whatsapp-platform plugin is enabled).

## QR pairing (the hard part: QRs rotate every ~20s and the CLI renders them as terminal ASCII — send a PNG instead)

1. `node bridge.js --pair-only --pair-json --session <dir>` in `~/.hermes/hermes-agent/scripts/whatsapp-bridge/` (run via `terminal background=true`, poll with process_manage). It emits JSON lines: `{event:'qr', qr:'<payload>'}`, `{event:'disconnected'}` (auto new QR), `{event:'connected'}`.
2. Wrap it (see /tmp/waqr/pairwrapper.js pattern): on each `qr` event, write the payload to a file and render `qrcode.toFile(png)` (npm `qrcode` in a scratch dir). Send the PNG to the user in chat — they scan with WhatsApp → Settings → Linked Devices → Link a Device. Say **"scan NOW"**; if expired, grab the latest `qr` event and re-render (no need to restart anything).
3. On success `creds.json` appears in the session dir (`me.id` = `<digits>:<n>@s.whatsapp.net`); exit code 0. Then set `.env` vars and restart gateway.

Pitfalls: `nohup`/heredoc patterns get hardline-blocked — use `terminal background=true` + process_manage. The wizard's session path and the runtime adapter's both resolve to `~/.hermes/whatsapp/session` via `get_hermes_dir("platforms/whatsapp/session", "whatsapp/session")` (legacy dir wins once populated) — keep them consistent. `WHATSAPP_ENABLED=true` only after pairing succeeds (an aborted wizard leaves a broken 30s bridge timeout on every gateway start).

## Ad-hoc send (no LLM round-trip)

```bash
curl -s -X POST http://127.0.0.1:3000/send -H 'Content-Type: application/json' \
  -d '{"chatId":"15035939414@s.whatsapp.net","message":"..."}'
```
Success = `{success:true, messageId}`. The bridge also has `/edit`, `/send-media`, `/send-poll`, `/health`, `/messages`.

## Config knobs (in `~/.hermes/.env`)
`WHATSAPP_ENABLED/MODE/DM_POLICY/GROUP_POLICY/REQUIRE_MENTION/ALLOWED_USERS/HOME_CHANNEL`. Re-pair any time with the same `--pair-only` flow; the session persists across reboots.
