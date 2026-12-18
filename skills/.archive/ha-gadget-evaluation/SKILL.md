---
name: ha-gadget-evaluation
description: "Judge a device, display, or SDK for HA or the assistant."
version: 1.0.0
author: Arthur
metadata:
  hermes:
    tags: [home-assistant, gadgets, epaper, esp32, displays, sdk-evaluation]
---

# HA / Gadget Evaluation

User pattern: sends a product link (often a Google Shopping / search-engine page or a JS-walled listing) and asks "is this good for HA or you?" — displays, devkits, gadgets, vendor SDKs.

## Always-on rules

- **Never fetch the search-engine URL** (Google Shopping / search-result pages are JS walls). Extract the product name and go to primary sources.
- **Verify the input method before commenting on "touch".** Check the spec for a touch panel — buttons + mic is not touch (reTerminal E1002: 3 buttons + mic, zero touch; user asked "is this a good touchscreen" — correct from the spec, not the listing title).
- **Model numbers are not sizes.** E1002 is 7.3″, not 10″. Always confirm size and resolution from specs.
- **Verify capabilities against a live source before asserting** (standing user rule) — vendor wiki, teardown, or a review that actually ran it; never the marketing page alone.
- **Answer in this order** (the shape the user expects): (1) "what it actually is" — correct the premise first (size, input, brain, price); (2) **fit for HA** — which integration path is *verified* (ESPHome? kiosk? vendor cloud?); (3) **fit for the assistant** — what the input side allows: real conversation surface vs display-only vs button-pager via webhook; (4) **verdict + price + which alternative in the current shortlist fits better**; close by offering the concrete next step (adapting a config for the house, spec'ing the build).
- **Vendor SDKs (e.g., Meta's Muse Gadgets)** centralize the brain in the vendor cloud and commoditize the edge. When evaluating for this user, always contrast with the local-brain path (ESPHome/HA/Hermes): which keeps data local and controllable from his HA box.

## Discovery workflow (in this order)

1. Vendor wiki / product page — curl usually works, but **don't guess wiki slugs** (`wiki.seeedstudio.com/<model>/` 404s); search instead.
2. **CNX-software search via headless Chromium** (pattern in the `headless-chromium-render` skill): `https://www.cnx-software.com/?s=<product term>` → results page. CNX covers nearly every embedded product with teardowns and, often, **Home Assistant integration tests** — a review that actually tested the HA/ESPHome path is worth more than the vendor page. Fetch the full articles with the same renderer and save the text.
3. **GitHub repo search API** — `curl -s https://api.github.com/search/repositories?q=<term>&per_page=10`. Confirms an SDK/ecosystem exists; a cluster of community forks within weeks of an SDK announcement = the ecosystem is real.
4. Pricing: vendor store + AliExpress — CNX reviews usually cite both.

## ePaper vs capacitive-touch decision rule

- **Slow-changing dashboard (zones, fan, battery, weather; updates every few minutes), always-on, low power, sunlight-readable** → ePaper. The refresh is the tax: mono ~2–3 s, 6-color ~17 s; color battery degrades with frequent refresh; ESP32-S3 = 2.4 GHz WiFi only.
- **Interactive control (tap-to-toggle, fast streams, video)** → capacitive touch: WT32P4C5-43S ($32 devkit), Guition ESP32-P4 series ($50–80), or Pi 5 + 7″/10.1″ touch kiosk for full Lovelace.
- An ePaper panel is a **second screen, not a terminal** — conversation with the assistant stays on the phone. Its input side (a few buttons) can be wired as a **pager**: button → authenticated POST to a Hermes webhook (documented first-class IoT trigger) → agent reply rendered as text on the panel.
- **SenseCraft (Seeed's no-code HMI cloud)** is the default firmware for the reTerminal E-series: nice dashboards (weather, RSS, gallery, AI layout) but cloud-account-dependent, no MQTT, and reported flaky on the non-ESPHome paths. **The ESPHome path is the one with verified HA working** — prefer it, and take the color model string from Seeed's wiki YAML (published CNX examples are for the mono variant).

## Device notes

- `references/epaper-displays.md` — reTerminal E1001/E1002: verified specs, ESPHome `waveshare_epaper` config skeleton, battery/refresh numbers, prices.
