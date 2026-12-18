# Monitor-script + prompt-file contract

The two files a change-watch cron job is made of.

## Script: `~/.hermes/profiles/<profile>/scripts/<name>_check.py`

- Shebang `#!/usr/bin/python3` — the cron scheduler executes scripts with the Hermes venv python; if the script imports packages (e.g. `playwright`), install them into that venv.
- Fetch: `curl` for static pages, Playwright for JS-rendered (persistent `user-data-dir` avoids fresh-profile bot walls).
- Output compact JSON of stable fields only (price/status per item). NO timestamps, counters, or request ids — the scheduler diffs output by hash; it must be byte-identical whenever state is unchanged.
- Keep a last-seen state file (e.g. next to the script). On change: emit `{"changed": [...], <key fields>}`. Unchanged: emit the same steady-state JSON as before.
- First run (no state file): emit the SAME shape as steady state with `changed: []` — never a distinct "baseline" shape. Then tick 2+ with no change is hash-identical: the watch sends exactly one confirmation ping (the baseline tick), stays silent, and only wakes on real changes.
- Fetch error: emit an error object. Do not treat an error as state; do not overwrite last-seen values with an error page.

## Prompt file: `~/.hermes/profiles/<profile>/scripts/<name>_prompt.txt`

Define per-output-shape behaviour in plain sentences:
1. `changed` non-empty → short message with old → new per item (a few lines max).
2. First run only (the baseline tick) → one brief confirmation the watch is live + a 3–4 line snapshot of the key items.
3. Error object → stay silent unless the same error persists across several recent runs (check `hermes cron runs <job id>`), then one warning that the watch is failing.
4. Never send anything for unchanged state.

The cron system supplies the `[SILENT]` suppression token to the agent itself — do not invent a custom silence token in the prompt.

## Job creation (CLI)

```bash
hermes cron create "every 7d" "$(cat <prompt-file>)" --name "<Name>" --deliver origin --monitor-script <name>_check.py
```

- The prompt is the second positional and accepts ONE token: multi-word prompts fail as flags; pass the prompt as a single quoted positional (the `$(cat file)` idiom), and give flags with `=`.
- Schedule durations: `every 30m`, `every 2h`, `every 1d`, `every 7d` — `1 week` is rejected.

## Verify

1. Run the script twice by hand; with unchanged state the two outputs must be byte-identical (hash them).
2. `hermes cron run <job id>` to force a tick; confirm the run row is `completed`; read `~/.hermes/profiles/<profile>/cron/output/<job id>/` and confirm the agent message matches the contract for that shape.
3. Record the job id; "stop the watch" → `hermes cron remove <job id>`. Remove monitors whose target has stopped existing (flight departed, sale ended) — do not let them tick into the void.
