---
name: "voice-note-transcription"
description: "Local whisper transcription of Telegram voice notes."
version: 1.0.0
author: agent
metadata:
  hermes:
    tags: [telegram, voice, audio, stt, transcription]
---

# Voice-note transcription (Telegram)

Use when the user sends an audio attachment and no transcript came with it, or explicitly asks to transcribe a file. Hermes auto-STT does not always produce a transcript (oversized files are dropped by the gateway before anything reaches you).

## Procedure
1. **Locate the file.** The path quoted in the message header may NOT exist on disk. Search `~/.hermes/cache/documents/native-inputs/` (any subdirectory) and `~/.hermes/cache/audio/` for the newest matching extension (`.ogg`/`.mp3`/`.m4a`). The size the header claims can be wildly wrong — verify with `ls -la` and `ffprobe -v error -show_entries format=duration,bit_rate` before planning (a "7.6 MB" note was 8.4 KB on disk). **Video attachments (`.mp4`) use the same flow:** extract the audio first — `ffmpeg -y -i <video> -vn -ar 16000 -ac 1 <out>.wav` — and treat the wav as a voice note; optionally pull 1–2 frames (a `select='eq(n\,0)+eq(n\,100)'` filter) for scene context — if the frames carry the message (a screen, a ticket), the audio is secondary.
2. **If the gateway skipped the file** (message shows "[Telegram audio file skipped: file size ... exceeds the 20 MB limit]"), there is nothing on disk — ask the user to re-send a smaller/shorter recording (or split it). Do not attempt to recover it.
3. **Transcribe with local openai-whisper** (installed in the system python3 on this Mac):
   ```python
   import whisper
   model = whisper.load_model("base")
   res = model.transcribe("<file>", fp16=False, language="en",
                           initial_prompt="<any text the user sent with the note>")
   print(res["text"].strip())
   for s in res["segments"]:
       print(f"[{s['start']:.1f}-{s['end']:.1f}] {s['text']}")
   ```
   `initial_prompt` anchors the vocabulary — it matters a lot on short clips.
4. Deliver the text verbatim; flag any segment that sounds garbled or uncertain instead of silently guessing.

## Pitfalls
- **Short clips (< ~5 s) garble under the `small` model; `base` + `language="en"` + `initial_prompt` is the reliable combo.** (Observed: small rendered a 2-word fragment as "There is a potential...."; base with the user's typed words as prompt produced the exact line.) Under ~3 s no single prompt is reliable — run 3–4 `initial_prompt` variants (one neutral, a few context guesses) and take the consensus; a 2-of-3 agreement on a 2–3 word phrase is the reliable read. An output several times longer than the clip's duration is a hallucination (a 2-second clip cannot contain a 15-word sentence) — discard it, don't quote it.
- `fp16=False` on this Mac (CPU-only; fp16 warns or fails).
- First use of a model size triggers a download (`small` ≈ 461 MB, `base` far less) — the progress bar is not a hang; prefer `base` to keep it snappy.
- Never present a transcript you didn't actually produce. If the pipeline fails, say so and ask for a text version or a smaller file.
