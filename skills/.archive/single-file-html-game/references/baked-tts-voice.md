# Baked TTS voice clips (non-English game voices)

Recipe for giving a single-file game a real non-English voice (e.g. Urdu rickshaw slang) without runtime TTS. Proven with ElevenLabs voice "Harry" on neon-drift: 52 phrases, 53s, 350KB raw / ~470KB base64 in a 612KB final file.

## 1. Pick the voice (the part that costs time)
- **All ElevenLabs pre-made voices report `language: en` in the voice list — do not filter by language field; it is useless for selection.** Character only emerges on LONG phrases. Audition 3–4 candidate voices on 2+ multi-word phrases (with a short English intro per voice so the user knows whose turn it is), concatenated into one WAV, and let the user pick. Short single-word samples make every voice sound identical — the user will say "it sounds the same to me" and you'll lose credibility.
- ElevenLabs multilingual model (`eleven_multilingual_v2`) reads native script (Urdu) in the correct accent; feed native script, not romanization. Free tier = 10,000 chars/month — check quota before the batch; the 52-phrase game cost ~100 chars.
- Open-source check (2026): Piper has no Urdu (only `ar_JO`); Kokoro-82M (Apache-2.0, onnxruntime, runs on M4) is English/Japanese/Chinese only. If the user wants non-commercial, the realistic answer is "no good Urdu open-source; here's the commercial option for a personal game" — let them decide.

## 2. Generate + shrink
- Batch-generate all phrases once (script that reads the voice id + phrase list); verify every file is non-trivial size and pairwise unique.
- **Re-encode 44.1kHz → 16kHz mono before base64** (3× size cut, inaudible for voice SFX). If `brew install ffmpeg` fails on this machine (Cellar permission denied — it has), use **PyAV** in a scratch venv (`pip install av`): it bundles the ffmpeg libs and handles decode/re-encode.
- Keep the source clips in the project tree (`games/<name>/voices/`) so the builder reads them from disk — do NOT paste 400KB+ of base64 into the builder script; generate the `VOICE_B64` literal from the directory at build time.

## 3. In-game playback (iOS-safe)
- Decode all clips to `AudioBuffer`s **once, on the first user gesture** (same hook as AudioContext creation) — iOS blocks decode before a gesture; use a pending flag so the decode request isn't re-fired per SFX call.
- Wrap playback in Web Audio (not `<audio>` elements): per-utterance **pitch jitter** (kills: deeper/lazier, hits: lighter/faster) is what makes repeated phrases stop sounding copy-pasted.
- **Throttle by priority:** in fast hit-bursts, kill calls pre-empt pending hit/verb calls so one line lands, not five stacked. Randomize within pools (bigger pools + jitter ≈ natural variety) — but keep the same random index for the on-screen text and the clip.
- The game stays offline: no API calls at runtime, no per-use cost.

## 4. Verification
- Headless Chromium needs `--autoplay-policy=no-user-gesture-required` or the AudioContext stays suspended and nothing plays (see playwright-mobile-verify for the spy details: `AudioBufferSourceNode.prototype.start` for buffer SFX).
- Assert both that all inlined clips `decodeAudioData` cleanly (proves base64 integrity) and that gameplay events actually start sources (proves the wiring).
