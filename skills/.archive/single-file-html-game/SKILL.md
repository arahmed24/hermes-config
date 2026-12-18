---
name: single-file-html-game
description: "Use when building single-file HTML games for phones."
metadata:
  hermes:
    tags: [games, canvas, single-file, html, mobile]
    related_skills: [playwright-mobile-verify]
---

# Single-file HTML game

Class: building or iterating a single-file HTML canvas game the user plays on a phone (e.g. neon-drift in `~/.openclaw/workspace/games/<name>/`). Hard constraint: no external dependencies — the file stays self-contained so it can be sent through Telegram and opened directly on a phone. Verify with the `playwright-mobile-verify` skill before claiming it works.

## Versioning + build workflow

- One file per version in the project dir (`<game>-vN.html`). To make a new version: `cp` the newest, then apply changes with a **deterministic Python builder script** (`/tmp/build_vN.py`): read the source, string-replace with `assert <anchor> in html` for every replacement, write out. Re-runnable and reviewable — never hand-edit 40KB+ of HTML in patches.
- **Keep the builder idempotent across versions:** before every build, `cp` the CLEAN previous version (vN-1, unpatched) over vN so the builder re-applies its patch stack onto known-good text — re-running a builder against an already-patched file corrupts its anchors. If a later patch step targets code that an EARLIER step of the same builder injected, run that patch against the built string in the same pass (the anchor doesn't exist in the source file). If a patch targets code that lives only in the base (e.g. an audio-`ensureRunning` hook), patch the final built string just before writing, not the builder script.
- After EVERY build: extract the largest `<script>` block and run `node --check` on it before booting a browser — this catches injection syntax errors (below) for free.
- When injecting code into an IIFE-structured game: **shared logic goes at true global scope** (where `var Game` / the main loop live) — state fields, helpers other modules call. Only render helpers that need the render IIFE's locals (glow function, time `t`) go inside that IIFE. Code inside one IIFE is invisible to another IIFE, and the resulting ReferenceError is silent per call site (one swallowed `addVerb` means every effect disappears with no error page). The same failure is silent when the consumer guards with `typeof X !== 'undefined'` fallbacks (typical after the builder's own defensive style): no error anywhere, the feature just quietly renders its default — which reads as a deploy/cache failure to the user. String-replace builders make this easy: an anchor that matches multiple occurrences (e.g. a reset line like `G.verbs = [];` that also exists inside `resetGame()`) injects a `var` into the wrong function scope. Anchor new shared state to a line that is unique AND already at global scope (e.g. `var G = window.Game = {`), assert the injection happened, and after building grep the output to confirm the declaration sits at column 0 outside any function.

## Pitfalls

- Unescaped apostrophes inside single-quoted JS strings (`'86'D'`, `'don't'`) = whole-page SyntaxError: every global dies, the page renders black/empty, and a plain page-load test reports no visible error. Use double quotes or "do not" in injected strings.
- Image inlining: **downscale before base64** — macOS: `sips -Z 192 in.jpg --out out.jpg`. A 1280px photo bloats to 350KB+ inlined; 192px JPEGs are ~30KB. The ~250KB budget applies to SPRITES; a final file with ~1 min of inlined 16kHz-mono voice clips lands ~600KB and still ships fine over Telegram and loads fast on a phone. Audio is the one asset class where the size is a feature (real voice), not bloat.
- User-supplied images usually already live in the project tree (ask where, then look under the game dir and the chat's media/inbound) — check before asking again.
- Capturing transient on-screen elements (popups, particles that live <1–2s): screenshot immediately on a polled state change (kill counter, verbs array), or force the state deterministically via `page.evaluate`; fixed sleeps miss the moment.

## Localized shout-text (Web Speech) & non-Latin canvas text

- **Non-English spoken shout-text: prefer pre-baked voice clips over Web Speech.** The cleanest path is offline TTS (ElevenLabs' multilingual model reads Urdu script in a proper Pakistani accent; open-source options like Piper/Kokoro have no Urdu) — generate every phrase once, shrink to ~16kHz mono, inline as base64, decode to `AudioBuffer`s on the first user gesture, play via Web Audio with per-utterance pitch jitter (kills deeper/slower, grazes lighter/faster) and a kill-over-graze throttle so rapid hits don't stack voices. Web Speech with romanized fallback is only the zero-cost fallback when no TTS is acceptable (commercial service vs. open-source tradeoff — surface it, let the user pick). Full recipe: `references/baked-tts-voice.md`.
- **Web Speech fallback (only if no pre-baked clips):** iOS/Android ship with English (and a few other) voices only; a `speechSynthesis` utterance in an uninstalled language (Urdu, Arabic, Hindi) produces a single exclamation-mark beep and no speech, with no error. Keep TWO strings per phrase: the display text in the original script (for canvas) and a romanized "say" form (for speech). On each shout, scan `speechSynthesis.getVoices()` for a voice whose lang matches the target (e.g. starts with `ur`); if found, speak the original script on that voice, else speak the romanized form on the default English voice — always audible. Call `speechSynthesis.cancel()` before every `speak()` so rapid in-game hits don't accumulate a spoken queue. This auto-detection also means if the user later installs the real voice in system settings, the game upgrades to genuine speech with no rebuild.
- **Canvas renders Arabic/Urdu correctly on its own** — `fillText` handles RTL word order and cursive letter joining; you do not need to reverse the string or set `direction`. Just give the `font` an Arabic-capable face before the generic fallback (iOS: `"Geeza Pro"`, plus `"Noto Naskh Arabic"`), set explicit color/size, and the script shapes properly. Confirm with a `vision_analyze` screenshot that letters connect (not tofu boxes).
- **One phrase per index, shared between text and voice:** pick the random index once, then draw the script from the display array and the speech from the parallel say array by the same index — otherwise the on-screen word and the shouted word disagree.

## Testing a feature's real creation path (Playwright)

- A state that you pre-seed via `page.evaluate` (placing objects, bumping counters) verifies the RENDER side but not the CODE that creates it — an injected-scope or wiring bug survives such a test green because the fake data bypasses the faulty path. Always also exercise the real path: trigger the actual event chain (kill → drop, tap → shoot) with a bot-driven run and assert on the produced objects. (Real path here = a deterministic one-step `G.update(dt)` with a controlled `Math.random` queue feeding the exact calls; note every other random consumer in that step eats queue values, so budget for them.)
- When the user reports a value that is provably old (a renamed label, an old shape) in the newest build: suspect a scope/wiring bug in YOUR new code first — check where your injected declaration actually landed in the built file before blaming their browser cache. Their observation of which feature is old vs new is precise and usually correct.
- `file://` pages: any relative `fetch`/XHR throws a console error (and fails test harnesses that watch pageerror) — guard such calls with a `location.protocol` http(s) check.

## Delivery to the user's phone (iPhone)

- Send the file as a chat attachment AND say exactly: tap file → Share (bottom-right) → Safari. **Quick Look does not execute JavaScript** — a black canvas in the Files preview is not a bug, and the file is already on the phone so no network is needed.
- On home Wi-Fi also offer a LAN URL: `python3 -m http.server <port> --bind 0.0.0.0` from the game dir (start via terminal `background=true`, verify with curl); find the active interface by looping `ipconfig getifaddr` over en0/en1/en6/en8 — the one with an IP may not be en0.
- A server bound to 127.0.0.1 is invisible to the phone — a common true cause of "works on desktop, not on phone." Check the bind address (`lsof -nP -iTCP`) before deep debugging.

## Public URL + client cache (the "I still see the old version" problem)

When the game is hosted on a real URL (user's setup: medusa nginx stack + caddy auto-TLS — full deploy recipe in `references/public-deploy-cache.md`):

- **"User reports old version": rule out your own code before blaming the browser.** If the report is about a value the newest build *changed* (renamed label, new shape) while other new features in the same build work, the suspect is a scope/wiring bug in the new feature's code (see Pitfalls), not the client cache — the build badge proving "newest" does not prove every feature in it is wired. Only after the live file checks out (curl + grep for the new marker) treat it as cache: browsers re-serve cached copies indefinitely; an already-open tab never re-reads headers no matter how correct they are. Use the user's screenshot as a version fingerprint (which feature is new vs old tells you exactly which intermediate deploy generation their phone holds) and hand them a versioned URL, not another explanation.
- **Keep the self-update machinery in the game on every future version** (it's built into neon-drift): a low-opacity BUILD badge (bottom-right) + polling a small `/ver.txt` every ~30s + a "new version — tap to update" banner that hard-reloads a timestamped URL. Redeploy ritual: bump the BUILD constant → scp the html → set `ver.txt` to match. Every older open copy then announces the update itself.
- **Cache headers must cover all paths, not just root** — a path-scoped header block matching only `/` still lets `/index.html` be cached; on these single-page deploys put no-store on every path.
