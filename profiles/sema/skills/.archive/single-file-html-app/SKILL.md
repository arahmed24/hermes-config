---
name: single-file-html-app
description: "Building single-file HTML apps or games for phone delivery."
version: 1.0.0
metadata:
  hermes:
    tags: [single-file, html, game, mobile, inline-asset, ios, deploy]
    related_skills: [playwright-mobile-verify]
---

# Single-file HTML apps for phones

Class: user wants an HTML app/game they can open directly on a phone — one file, zero external dependencies, shared via message attachment or LAN URL, must work in iOS Safari. Versioning pattern: pristine vN.html is the source of truth; each feature build produces v(N+1).html.

## Standing rules (always)

- **One file, no CDNs, no fetch.** All images base64-inlined, all JS inline. The file must work from `file://` and from any static server.
- **Payload budget ~200KB.** Inline downscaled images, never full-res sources (a full-res JPEG inlined as-is is ~10× the payload of the same image at phone-sprite size).
- **Idempotent rebuilds.** The build is a script (Python is fine) that applies anchored string-replaces with `assert anchor in html` on a **fresh copy of the pristine previous version**, writing the next version. Never patch already-built output — a re-run can't find anchors that a previous run already rewrote, and errors compound.
- **Gate every build with `node --check`** on the extracted largest `<script>` before booting any browser — a parse error otherwise kills every global and the browser suite fails with a baffling "X is not a function".
- **Verify with the playwright-mobile-verify skill** (Chromium iPhone/Android profiles + real WebKit + vision_analyze on the screenshot) before delivering.
- **Deploy both ways:** LAN static server (`python3 -m http.server <port> --bind 0.0.0.0` in the terminal's background mode; find the IP by scanning `ipconfig getifaddr` over candidate interfaces) **and** the file attachment. On iOS, the Files-app preview (Quick Look) does NOT execute JS — instruct: tap file → Share (bottom-right) → Safari. The LAN URL only works on the same Wi-Fi.

## Inlining images

1. Downscale first: `sips -Z 192 src.jpg --out small.jpg` (scales longest edge; 128–192px is sharp at phone sprite sizes).
2. Base64 in the build script: `data:image/jpeg;base64,...`.
3. Images decode asynchronously — draw with a `complete && naturalWidth > 0` guard and a procedural shape fallback until ready; never block game start on image load.

## JS structure traps

- **Injection point = scope.** In a multi-IIFE single file, symbols shared between IIFEs (state, helpers called from other IIFEs) must live at **global scope** (next to the top-level `var G` / function declarations); per-IIFE locals (canvas ctx, glow helpers, timing) stay inside their IIFE. A helper injected inside IIFE A is invisible to IIFE B — it loads **silently** and fails only at call time. After building, probe reachability from the page: `typeof injectedSymbol === 'function'`.
- **Apostrophes in injected JS strings.** If the build template is itself string-literal-delimited (Python single-quoted strings, shell), JS strings containing apostrophes (`'don't'`, `'86'D'`) get mangled. Write JS strings with double quotes or pick words without apostrophes; `node --check` catches what the browser suite would report confusingly.

## Audio (iOS-safe)

- Create/resume `AudioContext` **only inside a user gesture** (first tap); keep a `resume()` the game calls from its input handler.
- **In-game voice:** Web Speech API — `new SpeechSynthesisUtterance(word)` with low `pitch` (~0.3–0.5) and high `rate` (~1.4–1.7) sounds cartoon-robotic, matching on-screen text popups. Feature-detect `window.speechSynthesis` and wrap in try/catch (optional API; headless Chromium exposes it, so you can smoke-test the path there). Sync text and voice by picking the word **once** and passing it through the same event both systems subscribe to.
- **Cartoon SFX recipe:** hit = triangle oscillator with frequency exp-ramping down (deflating-balloon boing); kill = deeper boing + a short square "bap" ~100ms later; keep the original thump underneath so the change reads as flavor, not replacement.

## Non-Latin text (RTL/Urdu/Arabic) in canvas games

- Canvas `fillText` shapes Arabic-family scripts natively (ligatures, RTL order) — no extra work beyond a font that has the glyphs: use a font stack like `'Geeza Pro', 'Noto Naskh Arabic', -apple-system, sans-serif` (system Arabic fonts on iOS/Android/macOS).
- Voice: set `utterance.lang = 'ur-PK'` and pick the first voice from `getVoices()` whose lang starts with `ur`, preferring `-pk`. iOS has a built-in Pakistani Urdu voice; Android may not — the Web Audio SFX still plays, and a missing voice just means no spoken word (the code degrades silently, which is the desired behavior).
- Write non-Latin text as **raw UTF-8** in the build script, never as `\u` escape strings: escape sequences survive as literals into JS output, and any re-editing of the builder (sed/patch) silently double-escapes them (`\u0645` → `\\u0645`), printing literal backslashes on screen.
- Verify rendering with vision_analyze on a screenshot: ask specifically whether it is *connected script* vs boxes/tofu — that's the tell for a missing-glyph or shaping failure.
- Keep the English lines where the user needs them (controls, HUD numbers); the comedy/localized layer is the added text.

## When the user can't hear in-game audio (but code is verified)

- Instrument first (wrap `AudioContext` in an `addInitScript` to count oscillator starts; log `ctx.state`; hook `speechSynthesis.speak` to capture utterance text). If oscillators fire and `state === 'running'` after the first tap, the code path is proven — stop debugging code.
- On iPhone the usual culprits: the **silent/ringer switch** (mutes browser audio; check first) and ringer volume (Safari follows it, not media volume). Also: the user may have the pre-update file — say which build has the sound.

## User-preference notes (Asif)

- Terse command = full job: "add funny verbs" means text + sound + polish, verified with evidence, delivered with the updated file/link.
- Delivery format: file attachment + LAN URL + one honest caveat (Wi-Fi-only for the URL; Quick Look won't run it).
