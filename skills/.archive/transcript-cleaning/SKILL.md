---
name: transcript-cleaning
description: "Clean auto-caption video transcripts before delivering them."
version: 0.1.0
author: Arthur
metadata:
  hermes:
    tags: [transcripts, youtube, video, cleaning]
    related_skills: [youtube-content]
---

# Transcript Cleaning

Companion to the `youtube-content` skill (which only fetches). Auto-captions are phonetic: proper nouns (place names, brands, product names, people) come out mangled, and occasionally split across lines ("Tsukiji" → "origina sukij"). Delivering a raw transcript is a liability — clean it first.

## Fetch (on this host)

- The `youtube-content` Setup section does NOT work here: plain `uv pip install youtube-transcript-api` does not land in the Hermes venv the gateway runs. Use the Hermes venv python explicitly:
  - install: `uv pip install --python ~/.hermes/hermes-agent/venv/bin/python youtube-transcript-api`
  - run: `~/.hermes/hermes-agent/venv/bin/python ~/.hermes/skills/media/youtube-content/scripts/fetch_transcript.py <URL> --text-only --timestamps`

## Clean

1. From the video's domain, build a replacement-pair table (Python dict, lowercase keys): place names (with correct diacritics), transit terms, brand/product names, people. A 10-minute vlog typically needs 20–40 pairs. Write it as a script file via `write_file`, not a heredoc — large `python3 - <<EOF` payloads in the terminal tool can time out.
2. Apply, then run a second pass for case variants — one pass always misses some ("Jr" vs "JR").
3. Verify: grep for known manglings plus a spot-check of ~5 random lines. **Substring collision:** a mangling that only occurs *inside* an already-corrected word is a no-op, not a failure ("sukij" inside "Tsukiji" is already fine) — check word context before "fixing" it again, or you'll corrupt good text.
4. Save to `~/Documents/<slug>-<topic>-transcript.txt` with a header: source video + link, fetch date, and a list of residual known manglings (e.g. garbled proper names in one section) so the user knows what to double-check.

## Pitfalls

- The `youtube-content` skill's Setup is written for a different environment (plain `uv`); its Setup section misleads on this host — this skill's fetch section takes precedence for anything touching its script.
- A domain's proper-noun table is reusable across videos by the same creator (their show vocabulary, recurring locations) — check `/tmp` and prior `~/Documents` transcripts for a table to reuse before rebuilding.
