---
name: playwright-mobile-verify
description: "Verify web apps in headless mobile emulation first."
version: 1.0.0
metadata:
  hermes:
    tags: [testing, playwright, mobile, web, qa]
    related_skills: [dogfood]
---

# Playwright mobile verify

Class: a web page or canvas game "works on desktop but not on the phone" — or any need to prove mobile behavior with evidence instead of waiting on the user's device for the first pass. Headless Playwright with real touch emulation is the verification path.

## Setup (one-time per machine)

1. Check for cached browsers first: `ls ~/Library/Caches/ms-playwright/` — a pre-cached `chromium-*` means no download needed (e.g. left by other tooling).
2. Scratch dir: `mkdir -p /tmp/<name>-test && cd /tmp/<name>-test && npm init -y && npm install playwright --no-audit --no-fund`.
3. Launch with `PLAYWRIGHT_BROWSERS_PATH=$HOME/Library/Caches/ms-playwright node test.js` and verify `chromium.launch()` works BEFORE writing the full suite.

## Harness pattern

Copy and adapt `templates/harness.js`. Key patterns:

- **Device contexts:** iPhone via `devices['iPhone 14 Pro']` plus explicit `viewport`/`deviceScaleFactor: 3`/`isMobile: true`/`hasTouch: true`; Android has no built-in descriptor — hand-build it (Android Chrome UA string, viewport, `deviceScaleFactor` ~2.6, `isMobile`, `hasTouch`); desktop control = plain context + `deviceScaleFactor: 2`.
- **Real touch input:** mouse events never fire touch/pointer listeners. On **Chromium** use CDP: `const cdp = await ctx.newCDPSession(page); await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart'|'touchMove'|'touchEnd', touchPoints: [{x, y}] })` (empty `touchPoints` for touchEnd). **WebKit (the real iOS Safari engine) has no CDP** — use Playwright's `page.touchscreen.tap/move` there (needs `hasTouch: true` on the context; a plain desktop context has none — use mouse events there instead). Always include a WebKit run when validating an iPhone app: Chromium emulation can pass where Safari fails (and vice versa).
- **State assertions:** `page.evaluate()` on the page's global object (boot state, fps via a rAF counter over ~3s, entity positions, score).
- **Pause/visibility simulation:** `Object.defineProperty(document, 'hidden', {configurable: true, value: true})` + dispatch `visibilitychange` — asserts the app pauses instead of freezing (mobile browsers throttle rAF in background).
- **Single-file HTML** works via `file://` for logic checks; `python3 -m http.server <port> --bind 0.0.0.0` (start via terminal `background=true`) only for the real-device handoff.
- **Evidence:** screenshot each device profile and run the shot through `vision_analyze` before claiming "renders correctly".

## Real-device handoff

A server bound to 127.0.0.1 is invisible to the phone — a common TRUE cause of "works on desktop, not on phone". Before deep app debugging, check the running server's bind address (`lsof -nP -iTCP`). Then get the LAN IP by looping candidates — the active interface is not always en0: `for i in en0 en1 en6; do ipconfig getifaddr $i; done` — and share `http://<ip>:<port>/<page>`.

## Pitfalls

- Assert functional outcomes, not just "no errors": time-based checks ("score grows after N seconds") flake when the idle player can't hit anything. Make the bot ACT (drive the player toward a target entity) and assert the gameplay consequence (score/progress changed).
- The terminal tool rejects nohup/setsid/disown wrappers — start long-lived processes with the `background=true` parameter instead, and verify with a `curl` health check in a separate call.
- Mobile canvas performance rules of thumb: heavy `shadowBlur` glow melts phone GPUs (auto-degrade a quality scalar when measured fps drops), Web Audio context must be created/resumed inside a user gesture (iOS autoplay policy), and any rAF-only loop needs a setInterval stall guard because rAF is throttled when the app is backgrounded.
- Keep device profiles as data (one context object per device) so a new device is one entry, not a copy-paste of the whole test function.
- If the page under test was built/injected by a script, extract its largest `<script>` and run `node --check` on it before booting any browser — a syntax error (unescaped apostrophe inside a single-quoted JS string) kills every global and the suite fails with a baffling "X is not a function" instead of a parse error.
- Evidence for transient on-screen elements (popups, particles, banners that live <1–2s): trigger the screenshot immediately on a polled state change (e.g. a kill/verb counter) or force the state deterministically via `page.evaluate` — a fixed sleep after the event misses the element and the shot proves nothing. For **rotation/spin animation**, take two screenshots ~100ms apart with live entities and check via `vision_analyze` that each instance sits at a different angle, backed by the per-entity spin value read through `page.evaluate`.
- Write harness scripts with the file-write tool, not shell heredocs — long heredocs can arrive corrupted (truncated lines containing literal ellipses); a file write is verified intact.
- Headless Chromium exposes `window.speechSynthesis`, so Web Speech voice paths are smoke-testable in the suite (assert the utterance branch runs and throws nothing); other engines are not guaranteed to — production code must feature-detect, and a pass in headless Chromium is a smoke test, not proof of the spoken sound.
- To prove audio actually plays (not just is scheduled): wrap `AudioContext`/`webkitAudioContext` in `page.addInitScript` BEFORE navigation to count oscillator starts and expose `ctx.state`, and hook `speechSynthesis.speak` to log utterance text. Read `ctx.state === 'running'` after the simulated first tap — if oscillators are firing and the context is running, the code path is verified; downstream silence is a device setting (iOS silent switch), not the app. **Headless Chromium blocks autoplay by default, so launch with `--autoplay-policy=no-user-gesture-required` or the context stays `suspended` and the spy sees zero plays even when the code is correct.** For buffer-based SFX (decoded voice clips — the common pattern once a game has real baked audio), spy on `AudioBufferSourceNode.prototype.start`, NOT `AudioContext.prototype.start` (which has no `start`); oscillator-based effects never touch buffer sources, so a buffer-source spy legitimately reports 0 for them — match the spy to what the SFX actually uses, or both counters read 0 and prove nothing.
- Production pages that do relative `fetch()` (version polling, analytics) throw "URL scheme file is not supported" when the same page is tested via `file://` — the no-JS-errors check fails on the fetch, not the app. Guard relative fetches in the page with a protocol check (`/^https?:$/` against `location.protocol`); for single-file games that double as file:// Telegram deliverables this is required, not optional.
- Recent Playwright: `page.goto()` returns a Response — it has no `.content()`; call `page.content()` separately to read the page HTML.
- Time-based gameplay assertions flake on slow machines: a "score grows after N chase steps" check can fail once and pass on identical re-run. Treat a single failure in a timing-sensitive check as a re-run candidate before debugging.
