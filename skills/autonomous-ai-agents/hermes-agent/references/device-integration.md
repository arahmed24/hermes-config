# Connecting physical / IoT devices to Hermes

As of v0.21.7 (Oct 2026): **no official ESP32/gadget SDK in the repo** (checked: no `esp32`/`gadget` hits in the source tree; no hardware page in the docs). Hermes's own "gadgets" are software surfaces (desktop app, TUI, dashboard, chat platforms). Re-verify the absence against the live repo before repeating the negative.

The architecture is the inverse of a vendor gadget SDK: the brain is local (this machine) and devices talk *up* to it. Connection paths:

| Path | Role | Notes |
|---|---|---|
| **Webhook** (`hermes webhook add`) | device POSTs a sensor/event → wakes the agent | documented first-class "IoT sensor" trigger; HMAC security, `{templates}`, filters, zero-LLM `--deliver-only` for pure forwarding — see `references/webhooks.md` |
| **MCP** | device as tool provider (read sensors, flip relays) | MCP servers connect as tool providers — `references/native-mcp.md` |
| **`hermes proxy`** | any script on any device talks to the agent like the OpenAI API | OpenAI-compatible local proxy, no API-key friction |
| **Python library** | embed the agent in-process (e.g., a Pi running a small web server) | `from hermes-agent import AIAgent` |
| **homeassistant plugin** | the house talks both ways | HA as messaging platform + agent calling HA for actuation — prefer this over raw device for two-way control |

**Answer shape for "does Hermes have a [vendor] gadget SDK?":** no official one — but a $20 ESP32 that makes an authenticated HTTP POST *is* a Hermes gadget, with the reply landing on the user's phone. Two-way (agent driving the device's screen/speaker) is best done through HA/MQTT, not a raw webhook. Contrast with vendor SDKs (e.g., Meta Muse Gadgets): those centralize the brain in the vendor cloud (subscription) and commoditize the edge; Hermes localizes the brain and opens the edge.
