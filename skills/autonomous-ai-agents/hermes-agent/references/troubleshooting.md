# Troubleshooting

### Voice not working
1. Check `stt.enabled: true` in config.yaml
2. Verify provider: `pip install faster-whisper` or set API key
3. In gateway: `/restart`. In CLI: exit and relaunch.

### Tool not available
1. `hermes tools` — check if toolset is enabled for your platform
2. Some tools need env vars (check `.env`)
3. `/reset` after enabling tools

### Model/provider issues
1. `hermes doctor` — check config and dependencies
2. `hermes auth` — re-authenticate OAuth providers (or `hermes auth add <provider>`)
3. Check `.env` has the right API key
4. **Copilot 403**: `gh auth login` tokens do NOT work for Copilot API. You must use the Copilot-specific OAuth device code flow via `hermes model` → GitHub Copilot.

### Changes not taking effect
- **Tools/skills:** `/reset` starts a new session with updated toolset
- **Config changes:** In gateway: `/restart`. In CLI: exit and relaunch.
- **Code changes:** Restart the CLI or gateway process

### web_extract shows a stale page (result caching)
`web_search`/`web_extract` cache results for 20 minutes (PR #94618) — a
repeat fetch of the same URL within the TTL is served from cache, which
can look like "my website changes aren't showing up."

Automatic carveouts (always fetched live, never cached):
- localhost / 127.0.0.1 / `*.local` / `*.localhost` / single-label LAN
  hostnames / private + link-local IP ranges (dev servers, hot-reload
  builds, chat-GUI artifact previews)
- URLs matched by `security.website_blocklist`
- failed responses and keyless-rescue-served responses

Developing a site tested over the PUBLIC internet (Vercel/Netlify
preview, ngrok/cloudflared tunnel, staging domain)? Public DNS isn't
auto-carved-out — list the host in config.yaml:

```yaml
web:
  cache_exempt_hosts:      # always fetched live; effective immediately
    - mysite.vercel.app
    - "*.ngrok-free.app"
    - mysite.dev           # suffix match: also covers preview.mysite.dev
```

Blunt instruments: `web.cache_ttl_minutes: 1` (min) or
`web.cache_enabled: false` disables both caches entirely.

### Skills not showing
1. `hermes skills list` — verify installed
2. `hermes skills config` — check platform enablement
3. Load explicitly: `hermes -s name` (or the skill's own `/<name>` slash command)

### Gateway issues
Check logs first:
```bash
grep -i "failed to send\|error" ~/.hermes/logs/gateway.log | tail -20
```

Common gateway problems:
- **Gateway dies on SSH logout**: Enable linger: `sudo loginctl enable-linger $USER`
- **Gateway dies on WSL2 close**: WSL2 requires `systemd=true` in `/etc/wsl.conf` for systemd services to work. Without it, gateway falls back to `nohup` (dies when session closes).
- **Gateway crash loop**: Reset the failed state: `systemctl --user reset-failed hermes-gateway`

### Platform-specific issues
- **Discord bot silent**: Must enable **Message Content Intent** in Bot → Privileged Gateway Intents.
- **Slack bot only works in DMs**: Must subscribe to `message.channels` event. Without it, the bot ignores public channels.
- **Windows-specific issues** (`Alt+Enter` newline, WinError 10106, UTF-8 BOM config, line endings): see `references/windows-quirks.md`.

### Auxiliary models not working
If `auxiliary` tasks (vision, compression, session_search) fail silently, the `auto` provider can't find a backend. Either set `OPENROUTER_API_KEY` or `GOOGLE_API_KEY`, or explicitly configure each auxiliary task's provider:
```bash
hermes config set auxiliary.vision.provider <your_provider>
hermes config set auxiliary.vision.model <model_name>
```

### Routing auxiliary tasks to a cheap/free model
Not every aux label is a routable config key — verify before setting:
- `background_review` IS routable: `hermes config set auxiliary.background_review.provider <p>` + `...model <m>`, then verify with `hermes config get auxiliary.background_review`. On a different model than main, the review fork replays a compact digest (cache is cold anyway); if the route can't resolve it falls back to the main model with a user-visible warning, not silently. Gateway restart picks it up.
- `cache_warm` is NOT routable: `hermes config get auxiliary.cache_warm` warns it is not a recognized config key. Cache-warming keep-alives inherit the main model's client; the `cache_warm` label only meters spend for observers. Setting `auxiliary.cache_warm.*` is inert — don't promise a reroute from it.
- General rule: check `hermes config get auxiliary.<task>` for the unrecognized-key warning (and the source's task config) before claiming a task can be routed.

### "Reset permissions" / auto-approving everything
See `references/security-privacy.md` — wipe the "Always allow" stores, don't touch yolo mode.

### Python scripts fail with ImportError (PIL, numpy, etc.)
When running system Python (`/usr/bin/python3`) from the terminal tool, the Hermes venv's `PYTHONPATH` leaks into the environment and shadows system packages with incompatible venv versions. Fix: run with `env -u PYTHONPATH /usr/bin/python3 script.py`. This is especially common on macOS where Xcode's Python 3.9 coexists with the Hermes venv's Python 3.14.

### A cron/automation run "stops retrying" instead of finishing
The delivery reads like an apology — "I stopped retrying because I kept running terminal N times without making progress…" — instead of the task's output. This is the **tool-loop guard halting the turn**, not a crash: the job is still logged as completed and delivered, so it looks like a normal report.

Diagnose:
```bash
grep -n "Tool guardrail halted" ~/.hermes/logs/gateway.error.log | tail
grep -n "Turn ended: reason=guardrail_halt" ~/.hermes/logs/agent.log | tail
```
Both name the tool and the decision code (`identical_call_streak_halt`, `identical_cycle_halt`, `same_tool_failure_halt`). Thresholds: `~/.hermes/config.yaml` → `tool_loop_guardrails` (`hard_stop_after.idempotent_no_progress`, `hard_stop_after.same_tool_failure`), plus constants in `agent/tool_guardrails.py` (`STALL_GUARD_IDENTICAL_CALL_THRESHOLD = 3`, `no_progress_block_after`).

Why an unattended run is stricter than your interactive session: guardrail config is built with `platform=`, and `_ATTENDED_PLATFORMS` is `{cli, tui, desktop, acp, subagent, api_server}` — everything else (cron, telegram, whatsapp, …) is non-interactive, where `non_interactive_hard_stop_enabled: true` forces `hard_stop_enabled: true` regardless of an explicit `hard_stop_enabled: false`. A scheduled job halts where an interactive session would only steer.

Fix in the JOB PROMPT, not by raising thresholds: tell the agent that a blocked/refused call is a RESULT, not an invitation to retry the same command, and to switch approach once then report. Raising `hard_stop_after` is a last resort — it just moves the wall.

**Check the running process's start time before trusting a code fix.** A long-lived gateway serves the source tree as it was when it launched, so a merged fix is not live until it restarts:
```bash
ps -p <gateway_pid> -o lstart=
git -C ~/.hermes/hermes-agent log -1 --format='%ad %s' --date=iso -- <path/to/changed/file>
```
If the process started before the fix commit, restart the gateway (or let the supervisor reload) — otherwise you will conclude the fix "didn't work" when it was never running. Same trap for any agent-behaviour fix that appears ineffective.

**A fix being an ancestor of HEAD does NOT mean it is live.** `git merge-base --is-ancestor <fix> HEAD` can pass while the running process is older than the fix commit — the checkout moved, the process didn't. Compare the process start time against the fix commit's date, not HEAD's date:
```bash
ps -p <gateway_pid> -o lstart=
git -C ~/.hermes/hermes-agent log -1 --format='%ad %s' --date=iso <fix-commit>
```
When the process predates the commit, the fix is dead code until restart — say so plainly rather than debugging the fix itself.

