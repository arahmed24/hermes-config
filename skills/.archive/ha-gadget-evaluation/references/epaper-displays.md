# reTerminal E1001 / E1002 (Seeed, ESP32-S3 ePaper)

Verified from the CNX review (Dec 2025 — unbox, teardown, and a hands-on ESPHome + Home Assistant test) and the launch article (Sep 2025).

## Specs (both models)

- E1001: 7.5″ **monochrome** ePaper. E1002: 7.3″ **6-color** ePaper. ("1002" is a model number, not a size.)
- 800×480. ESP32-S3: 2.4 GHz WiFi only (no 5 GHz), BLE.
- 2,000 mAh Li-Po (7.4 Wh), USB-C, power switch, microSD, **3 physical buttons + microphone (no touch panel)**, 8-pin expansion header, wall-mount hole, stand.
- Power drawn only when refreshing. Advertised ~3-month battery; review saw noticeably shorter on the color model cycling screens with 5-min refresh.
- Refresh time: mono 2–3 s, **color ~17 s per full refresh**.
- Prices: E1002 $109 Seeed / ~$105 AliExpress; E1001 $79 / ~$74.

## Integration paths

1. **ESPHome + Home Assistant (recommended; the path verified working in the review).** ESP32-S3 `devkitc-1` board, esp-idf framework, `display: platform: waveshare_epaper`. Reviewed E1001 (mono) config: SPI clk 7 / mosi 9 / cs 10 / dc 11 / reset 12 (inverted:false) / busy 13 (inverted:true); model `7.50inv2` (`7.50inv2alt` for complex content); `update_interval: 300s`. **The color E1002 uses a different 50-pin FPC — take its model string from Seeed's wiki YAML**, not the mono example.
2. **SenseCraft HMI (vendor cloud, default firmware).** No-code web dashboards: weather, RSS, gallery/slideshow, web embeds, AI image/layout generator. Requires a Seeed account + pair code. No MQTT support; user reports the non-ESPHome (Arduino) path as flaky (screen freezes, `serial.print` unsupported).
3. **Meta Muse Gadgets SDK** lists the E1002 as a recommended ESP32 target — that wires it to Meta's cloud brain, not to the user's HA.
