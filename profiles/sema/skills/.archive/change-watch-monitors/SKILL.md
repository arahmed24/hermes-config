---
name: change-watch-monitors
description: "Use for recurring change-only watches (prices, flights)."
version: 0.1.0
author: sema
metadata:
  hermes:
    tags: [Monitoring, Cron, Alerts, Prices, Browser]
---

# Change-Watch Monitors (cron)

Build a recurring monitor that fetches a remote source, compares against last-seen state, and wakes the agent ONLY when something changed. This is the pattern for "keep an eye on X and tell me if it delays / drops / changes — no noise otherwise."

Prefer this over an agent-tick cron job when: the user wants change-only notification, every tick needs a real browser (JS-rendered pages), or the cadence is tighter than an agent run is reasonable (minutes/hours).

## Procedure

1. **Prototype the fetch in the foreground first** — never schedule a monitor you haven't seen work. Use `curl` for static pages; Playwright for JS-rendered ones (system python works; pin `executable_path` to the installed Chrome and a persistent user-data dir). Only after one foreground fetch returns the fields you need, build the script.
2. **Write the monitor script** at `~/.hermes/profiles/<profile>/scripts/<name>_check.py` following the contract in `references/monitor-script-pattern.md`: hash-stable JSON output, last-seen state file, steady-state shape from the first run onward.
3. **Write the prompt file** at `~/.hermes/profiles/<profile>/scripts/<name>_prompt.txt` defining per-output-shape behaviour (changed → short alert; first run → one confirmation with compact snapshot; error → silent until it persists across runs; unchanged → never message).
4. **Create the job** via CLI (multi-word prompts fail as flags — see the reference):
   ```bash
   hermes cron create "every 7d" "$(cat <prompt-file>)" --name "<Name>" --deliver origin --monitor-script <name>_check.py
   ```
   Durations: `30m`, `2h`, `1d`, `7d`, … — `1 week` is rejected.
5. **Verify end-to-end**: run the script twice by hand (outputs must hash identically with unchanged state); force a tick with `hermes cron run <job id>`; confirm the run row is `completed`; read `~/.hermes/profiles/<profile>/cron/output/<job id>/` and confirm the agent message matches the prompt contract (one confirmation, then silence).
6. **Record the job id** and tell the user how to cancel ("stop the watch" → `hermes cron remove <job id>`). Remove the monitor when the target stops existing (flight departed, sale ended) — do not let it tick into the void.

## Pitfalls

- Any volatile field (timestamp, counter, request id) in monitor output — the scheduler diffs by hash; byte-identity is what suppresses noise.
- A distinct "baseline" output shape on first run — it produces two different hashes and a second spurious wake; first run must emit the steady-state shape with `changed: []` so the watch sends exactly one confirmation ping, then silence.
- Multi-word cron prompt as a `--prompt`-style flag — the CLI prompt argument accepts one token; pass the prompt as a single quoted positional, typically `"$(cat file)"`.
- Assuming the cron scheduler uses system python — monitor scripts run under the Hermes venv python; install the script's dependencies into that venv and pin the shebang to it.
- Scheduling before a single foreground fetch has succeeded.

## Verification

- Two consecutive manual script runs hash-identical with unchanged state.
- Forced `cron run` row shows `completed`, and the output file's agent message matches the prompt contract for that run's shape.
- Job id recorded; user told how to cancel.

## Related

- `references/monitor-script-pattern.md` — full script + prompt contract with worked JSON shapes.
- `references/refurb-iphone-pricing.md` — worked instance: Back Market UK refurb iPhone price grid, per-model lowest-price extraction, and the value-analysis framing the user accepted.
