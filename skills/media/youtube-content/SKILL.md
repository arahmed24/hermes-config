---
name: youtube-content
description: "YouTube: find & rank videos, transcripts to summaries, threads, blogs."
version: 1.0.0
author: Teknium (teknium1), Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [YouTube, Video, Transcripts, Media]
    related_skills: []
---

# YouTube Content Tool

## When to use

Use when the user shares a YouTube URL or video link, asks to summarize a video, requests a transcript, wants to extract and reformat content from any YouTube video — or asks you to *find* videos on a topic (rank by views, check whether a course/series exists, compare candidates). Finding uses headless Chromium (section below); everything else uses the transcript flow.

Extract transcripts from YouTube videos and convert them into useful formats.

## Setup

Use `uv` so the dependency is installed into the same Hermes-managed environment
that runs the helper script. `uv pip` refuses without a virtualenv — create one
in the skill dir first (one-time):

```bash
cd SKILL_DIR && uv venv && uv pip install youtube-transcript-api
```

## Helper Script

`SKILL_DIR` is the directory containing this SKILL.md file. The script accepts any standard YouTube URL format, short links (youtu.be), shorts, embeds, live links, or a raw 11-character video ID.

```bash
# JSON output with metadata
uv run python SKILL_DIR/scripts/fetch_transcript.py "https://youtube.com/watch?v=VIDEO_ID"

# Plain text (good for piping into further processing)
uv run python SKILL_DIR/scripts/fetch_transcript.py "URL" --text-only

# With timestamps
uv run python SKILL_DIR/scripts/fetch_transcript.py "URL" --timestamps

# Specific language with fallback chain
uv run python SKILL_DIR/scripts/fetch_transcript.py "URL" --language tr,en
```

## Searching YouTube & video metadata (headless Chromium)

Use when the task is *finding* videos rather than transcribing a known URL. YouTube search and watch pages are JS-rendered — curl gets you the consent wall, so use headless Chromium (see `headless-chromium-render` for the launch pattern).

**Consent cookies are mandatory — without them the results page loads but the query returns an empty array with no error:**

```python
await ctx.add_cookies([
    {"name":"SOCS","value":"CAI","domain":".youtube.com","path":"/"},
    {"name":"CONSENT","value":"YES+cb.20210328-17-p0.en+FX+419","domain":".youtube.com","path":"/"},
])
```

**Search**: `https://www.youtube.com/results?search_query=<urlencoded>` → `wait_for_selector("ytd-video-renderer")`, then per renderer read `a#video-title` — the real title is in the `title` attribute, and the `href` carries a `pp=` tracking param: cut at `&` for a clean `watch?v=ID`. The `#video-description` span is usually empty; don't rely on it.

**Watch-page metadata**: after `domcontentloaded` + ~2s, read `window.ytInitialPlayerResponse.videoDetails` — `viewCount`, `lengthSeconds`, `ownerChannelName`, `shortDescription`. Pitfalls:
- Fields arrive as **strings** — cast before any arithmetic or the script crashes on `//`.
- In the headless shell, `ownerChannelName` / channel link nodes often stay **empty** (consent wall blocks hydration). Don't assert who's on camera from a headless watch page — mark attribution unverified or cross-check another source.
- `og:title` / meta description do hydrate fine and are safe for title checks.

Then feed the chosen video ID(s) into the transcript flow above.

## Output Formats

After fetching the transcript, format it based on what the user asks for:

- **Chapters**: Group by topic shifts, output timestamped chapter list
- **Summary**: Concise 5-10 sentence overview of the entire video
- **Chapter summaries**: Chapters with a short paragraph summary for each
- **Thread**: Twitter/X thread format — numbered posts, each under 280 chars
- **Blog post**: Full article with title, sections, and key takeaways
- **Quotes**: Notable quotes with timestamps

### Example — Chapters Output

```
00:00 Introduction — host opens with the problem statement
03:45 Background — prior work and why existing solutions fall short
12:20 Core method — walkthrough of the proposed approach
24:10 Results — benchmark comparisons and key takeaways
31:55 Q&A — audience questions on scalability and next steps
```

## Workflow

1. **Fetch** the transcript using the helper script with `--text-only --timestamps` via `uv run python`.
2. **Validate**: confirm the output is non-empty and in the expected language. If empty, retry without `--language` to get any available transcript. If still empty, tell the user the video likely has transcripts disabled.
3. **Read the transcript**: the script emits the whole transcript as a **single line** — `read_file` truncates long lines and you will only see the opening seconds. Re-flow first (`textwrap.wrap(text, ~900)` written to a file, then `read_file`). If the result still exceeds ~50K characters, split into overlapping chunks (~40K with 2K overlap) and summarize each chunk before merging.
4. **Transform** into the requested output format. If the user did not specify a format, default to a summary.
5. **Verify**: re-read the transformed output to check for coherence, correct timestamps, and completeness before presenting.

## Error Handling

- **Transcript disabled**: tell the user; suggest they check if subtitles are available on the video page.
- **Private/unavailable video**: relay the error and ask the user to verify the URL.
- **No matching language**: retry without `--language` to fetch any available transcript, then note the actual language to the user.
- **Dependency missing**: `uv venv` (in the skill dir) then `uv pip install youtube-transcript-api`, and retry.
