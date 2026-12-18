---
name: "resume-project-in-new-chat"
description: "Resuming or moving a project discussion into a new chat/topic: locate prior context in workspace memory, then hand off doc status and open items."
---

# Resume a project conversation in a new chat

Trigger: user asks to "move", "continue", or "pick up" a project discussion in this new chat/topic. Chat history cannot be migrated between Telegram chats; the workspace record is what is portable.

## Steps

1. Say in one line that the chat history itself cannot be moved, that you will summarize where the project stands and continue here.
   Done when: the user's next message engages with the summary instead of expecting a migrated thread.
2. Grep the daily memory files once for the project name plus its core acronym: `grep -il "<name>\|<acronym>" memory/*.md`.
   One pattern only; do not grep media directories, transcripts, or binary files.
   A no-output result is a stop signal: do not re-run the identical command. At most one retry with a modified query (broader term or directory); then ask the user for a pointer instead of widening the search.
   Done when: you have at least one memory hit, or you have asked the user for a pointer after at most two searches.
3. From the newest hit, extract the canonical docs location (workspace directory) and the last open questions.
   Done when: you can name the docs directory and the pending decisions before opening any doc.
4. `ls` the docs directory; read the README and the latest status/roadmap docs; re-verify the open questions against the newest doc log entry.
   Done when: every status claim you will make is backed by current docs, not memory alone.
5. Reply with: the doc list (one line each), where the work stopped (pending user decisions), and one concrete next step. Do not paste full doc contents.
   Done when: the user can resume without re-reading the docs.

## Pitfalls

- Daily memory files are the project index; the docs live in the workspace, not in the chat. If memory has no hit, ask rather than scanning other directories.
- Keep sibling projects separate: if a memory entry flags a related-but-distinct idea, do not blend it into the summary.
