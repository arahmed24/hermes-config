---
name: "diagnose-unresponsive-hermes-agent"
description: "Use when a Hermes agent goes silent. Fault ladder steps."
---

# diagnose-unresponsive-hermes-agent

A Hermes agent (profile) goes silent — the person it serves says "it's not working".
Work the ladder in order; each step either clears the layer or names the fault.

## Steps

1. **Gateway + transport are usually innocent.** `hermes -p <profile> gateway status`
   and `tail ~/.hermes/profiles/<p>/logs/gateway.log`. "Telegram polling confirmed
   healthy: getUpdates progressing" means messages are arriving. Named profiles are
   served by the default-profile multiplexer, so a per-profile "not running" is normal.

2. **Did inbound messages arrive?** `grep "inbound message" gateway.log`. If yes, the
   fault is downstream of transport — stop debugging Telegram.

3. **Read the failed turns themselves** — the fastest ground truth. Open
   `~/.hermes/profiles/<p>/state.db`, table `messages`, newest rows first
   (`role`, `content`, `timestamp`). Assistant text like "Your request was not
   processed" / "This turn did not complete" = turns are dying. Timestamps (epoch)
   date the onset — compare against when infra last changed.

4. **Read the real error from the log, not from the symptom.**
   `grep -B5 "below the minimum 64,000" logs/*.log` (and again for `APIConnectionError`).
   The distinguishing pair:
   - `openai.APIConnectionError` + `base_url=http://...` → endpoint unreachable (step 5/6).
   - `context window of 32,768 tokens, which is below the minimum 64,000` → the model
     server's window is too small (step 7).

5. **Reach the model endpoint the way the agent does — by name.**
   `python3 -c "import socket;print(socket.getaddrinfo('<name>',None,socket.AF_INET))"`
   and `curl http://<name>:<port>/v1/models`. **Do not trust `dig` alone**: `dig` queries
   DNS directly, while every app uses getaddrinfo/mDNSResponder, which can serve a
   *stale cached* answer for a CNAME'd name. `dig` returning the LAN IP while
   getaddrinfo returns a public WAN IP means none of the agent's calls can connect.
   Fix per profile (never hand-edit `config.yaml`):
   `hermes -p <profile> config set model.base_url http://<LAN-IP>:<port>/v1`,
   or pin the name in `/etc/hosts`. Re-read the profile config afterwards to confirm
   the value landed.

6. **Confirm the process behind it is actually up.** For a vLLM container:
   `docker ps -a --format "{{.Names}}\t{{.Status}}\t{{.Ports}}"` — `Exited (0)` with a
   clean SIGTERM shutdown means someone ran `docker stop` (which overrides
   `unless-stopped`). `docker start <name>` restores the exact original config; prefer
   it over re-creating. Verify with a real `/v1/chat/completions` call, not just `/v1/models`.

7. **Hermes refuses any model with < 64,000 tokens of context** (`MINIMUM_CONTEXT_LENGTH`
   in `agent/model_metadata.py`, enforced by `_enforce_minimum_context`). This is a hard
   floor enforced at agent init, so *every* turn dies with it. The message names the
   remedy: start a local server with ≥64K (vLLM: `--max-model-len`). Setting
   `model.context_length` above what the server really serves is NOT a fix — the agent
   would send prompts the server cannot hold. A local server's window is a runtime
   setting, so the only real fix is raising it at the server.

8. **Right-size the serving config by the memory numbers, not by guesswork.**
   `docker logs <vllm> | grep -iE "KV cache size|Available KV|GPU KV|memory profiling|weights"`
   gives weights + KV GiB and the token capacity. KV GiB/token ≈ total KV GiB ÷
   "GPU KV cache size" tokens; multiply up to size the new window. If it does not fit in
   one GPU, raise `--tensor-parallel-size` (note the other GPU's occupants first).

9. **Rebuild a vLLM container safely when its config must change** (changing
   `--max-model-len` / tensor parallelism needs a recreate, not a restart):
   - Capture the *full* host config first, not just `Cmd`:
     `docker inspect <c> --format` for `DeviceRequests`/`--gpus`, `IpcMode`,
     `ShmSize`, `Binds`, `PortBindings`, `RestartPolicy`, image, and env —
     recreating from `Cmd` alone silently drops GPU pinning and `--ipc host`.
   - Check the other GPU's occupants (`nvidia-smi --query-compute-apps=...`)
     before raising tensor parallelism onto it.
   - Write the rebuild as a script file and `scp`-then-run it on the host rather
     than quoting JSON (e.g. `--compilation-config`) through an SSH command line.
   - **Preserve the old container for rollback**: `docker stop` it, `docker rename`
     it to `<name>-tp1-prev` (or similar), then `docker run` the replacement
     under the original name. Rollback is then stop/rename-back/start — never
     `docker rm` the only known-good config.
   - Keep every other argument identical to the captured config; change only the
     parallelism / context-length arguments the sizing math justified.

10. **Verify each layer with a real artifact, in order.**
    - Poll `/v1/models` until it answers and check `max_model_len` ≥ 64,000
      yourself — a TP change plus CUDA-graph compile takes minutes, so poll
      with a generous loop instead of assuming a startup time.
    - Make a real `/v1/chat/completions` call (a tiny deterministic prompt);
      `/v1/models` answering proves nothing about generation.
    - Confirm headroom from the server log (`GPU KV cache size` tokens and
      `Maximum concurrency for <window> tokens`) — the new window should pass
      the 64K floor with margin, not sit exactly on it.
    - Run a real turn through the affected profile in a fresh session/dir
      (`hermes -p <profile> -z "Reply with exactly the word PONG..."`, exit 0 +
      expected output), then grep the profile's `agent.log` for the new
      `base_url` and a `response ready` line — that proves the live gateway,
      not just a one-shot CLI, uses the fix. Repeat for every sibling profile
      sharing the endpoint.

11. **Check the profile has a fallback chain — an empty chain turns a hiccup into an outage.**
    `hermes -p <profile> fallback list`; "No fallback providers configured" means a dead or
    flaky primary is a dead agent, silently. Configure it with
    `hermes fallback add` (same picker as `hermes model`) or by writing
    `fallback_providers` (source of truth; legacy `fallback_model` is merged in after and
    deduped by provider/model/base_url). Entries are tried in order on rate-limit, 5xx, or
    connection/timeout errors; the log records `Fallback activated: <primary> → <fallback>`.
    Verify with `hermes -p <profile> fallback check --live` (static-only `check` will not
    prove inference works).

12. **Profiles do NOT inherit the default profile's `.env`.** A fallback entry that reads
    `Auth FAIL — No usable credentials found for <provider>` means the provider's API key
    lives only in `~/.hermes/.env` and the profile needs its own copy in
    `~/.hermes/profiles/<p>/.env`. Without it the chain is decorative: the failover
    auth-errors and the agent stays silent. Copy the key in, keep perms 600, then re-run
    `fallback check` — it must read `Auth ok`.

13. **Prefer the CLI's own config writer over hand-editing YAML** (it preserves comments).
    `hermes config set` cannot express a list value, so for chains write through
    `load_config`/`save_config`. Profile selection is by env, not an argument: set
    `HERMES_PROFILE`/`HERMES_HOME` per profile. Run it with
    `~/.hermes/hermes-agent/venv/bin/python3` — the `tools/python-3.x` interpreter and
    system `python3.9` both lack `ruamel.yaml`. Back up the config first.

## Migrating a Hermes home between machines (e.g. Mac Mini → Mac Studio)

After moving `~/.hermes` to a new machine/user, every chat can die with
`workspace_unavailable` ("This chat's working folder no longer exists") because the old
home path is baked into `state.db`. Three places must be rewritten together — patching
only one leaves the refusal live:

1. `sessions.cwd`
2. `state_meta` rows keyed `gateway.local_policy.v1:<session_id>` — both
   `policy.cwd` and the nested `policy.terminal_json.TERMINAL_CWD`
3. `gateway_routing.scope` and `entry_json` (delete stale-scope duplicates first — a
   bulk re-scope hits `UNIQUE constraint failed` when both scopes hold the same key)

**Never rewrite a receipt's `profile_id`.** It is one of the three sha256 inputs to the
session id (`local_session_id` in `persistence/authority/bindings.py`:
`sha256(json.dumps([profile_id, principal_id, request_id]))`). The ownership check in
`gateway/session_local_recovery.py:owned_receipt` recomputes that hash, so a rewritten
`profile_id` makes every stored id un-derivable → `ValueError: identity mismatch` →
*every* turn of that session is refused, and the error is unrecoverable in-place (you
cannot recompute the id without renaming the `state_meta` key, the `sessions` row, and
every route that embeds it). `policy.cwd` and `TERMINAL_CWD` are safe to rewrite — those
are the fields `workspace_ready` actually checks. The code's own docstring says
`profile_id` is "kept as stored" precisely so a moved home still owns its rows.

Detect damage before editing: for each receipt, check
`session_id == local_session_id(stored profile_id, principal_id, request_id)`. Any row
failing that was broken by a `profile_id` rewrite. If you already did it, restore
`profile_id` to the minting value (`/Users/<old-user>/.hermes`) and leave `policy.cwd`
at the new home — that clears the mismatch without touching live paths.

Also sweep the cron layer: `~/.hermes/cron/jobs.json` (`schedule.display`,
`schedule.expand`, prompt text, `script`) and `state_meta` rows keyed
`cron:jobs:<job_id>` (the `schedule` field) carry the old path too, and a cron prompt
that still says `cd /Users/<old> && …` will keep failing.

Verify with a real turn (`hermes -z "…"`) *and* a grep of `logs/gateway.log` for
`identity mismatch` / `workspace_unavailable` after a restart — a clean `gateway status`
proves nothing. Back up `state.db` before each pass; at ~1.9 GB the copy is cheap and
the receipt rewrite is the one edit you cannot undo.

## Pitfalls

- **A retired container is documentation.** An older container with the same name prefix
  (`<name>-tp2-old`) records the arguments that used to work — parallelism and
  `--max-model-len` included. Diff it against the current one before inventing a config.
- **Correlate the failure onset with the last infra change** from the oldest log you have
  (`agent.log.1` can span months). "Errors begin the morning after the server config
  changed" is the real root cause; a later outage is a second, independent fault.
- **Expect more than one fault.** A stopped container and a stale DNS answer can coexist;
  fixing one exposes the other. Fix and re-test one layer at a time.
- **Multiple profiles often share one endpoint** — check every profile's `config.yaml`
  (`model.base_url` *and* `custom_providers`) before declaring the blast radius.
- **A "flaky" local primary is often just a cold model.** An Ollama-style endpoint with the
  default ~5-minute keep-alive unloads a large model after idle, so the next request stalls
  while it reloads (`ollama ps` shows `Stopping...`) and failover engages. The chain is
  working as designed; fix the primary with `OLLAMA_KEEP_ALIVE=-1` if it should stay warm.
  No service restart needed if a bridge/proxy fronts it: pass `"keep_alive": "24h"` in the
  proxied `/api/chat` request bodies (streaming and non-streaming) — every request refreshes
  residency, and `ollama ps` then shows `UNTIL 24 hours from now`. Signature of the cold
  failure: non-streaming calls succeed but streaming calls return `HTTP 000` at ~8s
  (upstream headers delayed until model load finishes, past the client's read timeout);
  the same streaming request succeeds instantly once the model is resident.
- **Do not "fix" a primary by editing a profile's `custom_providers` list** when the ask was
  only to change routing — the active route is `model.default` + `model.base_url`.
  Leave unrelated provider entries untouched.
- **Do not verify a turn with a one-shot on a session that is already long** — it aborts
  on context length before it ever calls the model. Use a fresh session for the test.
- Judge against the live system: a model server can answer `/v1/models` and a warm
  single-shot completion while still being unusable to the agent, because the block is
  the *context window*, not connectivity.
- **Do not restart the gateway from inside a gateway session to apply an unrelated
  pending update while fixing this.** A restart kills the session you are repairing
  from. If `hermes gateway status` reports a restart owed (pre-update code), report
  the exact external command (`launchctl kickstart -k gui/$(id -u)/ai.hermes.gateway`)
  and leave it to the user — the model-endpoint fix is independent of gateway code
  version, since the 64K floor exists in both.
