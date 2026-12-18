---
name: "manage-remote-ollama"
description: "Manage and benchmark Ollama models on a remote Mac/box over SSH — delete, pull, and measure warm tok/s. Use when setting up or testing a model host."
---

# Manage & Benchmark Remote Ollama

Drive Ollama on a remote machine over SSH: list, delete, pull, and measure real (warm) throughput. Use when setting up or testing a model host.

## Connect
- SSH to the host. If the hostname's host key has changed, pin by IP instead (see `diagnose-ssh-hostkey-change`).
- Confirm Ollama is up first: `curl -s http://127.0.0.1:11434/api/version`. If the port is closed, the service isn't running — start it (`brew services start ollama` or open the Ollama app) before anything else.

## List models
`curl -s http://127.0.0.1:11434/api/tags` → JSON array of `{name, size, details:{parameter_size, quantization_level}}`.

## Delete a model
- **Use `DELETE /api/delete`, not `POST /api`.** `curl -X POST http://127.0.0.1:11434/api -d '{"name":"X","action":"delete"}'` returns **404** on current Ollama. The working call:
  `curl -X DELETE http://127.0.0.1:11434/api/delete -d '{"name":"X"}'`
- Verify with `/api/tags` afterward.

## Pull a model (from a non-interactive SSH session)
- **`nohup ollama pull X` fails with "command not found"** — non-interactive SSH doesn't load the user's PATH. Use the full binary path:
  `nohup /opt/homebrew/opt/ollama/bin/ollama pull X > /tmp/pull.log 2>&1 &`
- **macOS has no `timeout` command** — don't wrap the pull in `timeout`; background it and poll the log instead.
- Poll `tail /tmp/pull.log` and `/api/tags` until the model appears.

## Benchmark (warm, not cold)
- The **first** generation after a pull includes the one-time model load into memory and reads far too slow. **Always run a second, warm request** for the real number.
- Use the OpenAI-compatible endpoint:
  `POST http://127.0.0.1:11434/v1/chat/completions` with `{"model":"X","messages":[{"role":"user","content":"..."}],"max_tokens":512,"temperature":0.7,"stream":false}`
- tok/s = `usage.completion_tokens / (t1 - t0)`.
- **Write the Python to a file on the host and run it** (`python3 /tmp/bench.py`) — inline heredocs with f-strings get mangled by SSH escaping.

## Notes
- On a 32GB machine a ~18-20GB model is tight; have the user close heavy apps before benchmarking or the box may sleep mid-run.

## Make the host reachable from the gateway (network binding)
- Ollama on a remote Mac **defaults to `127.0.0.1`** — the gateway/mini gets `Connection refused` even though ping works. Diagnose with `lsof -nP -iTCP:11434 -sTCP:LISTEN` (it shows `127.0.0.1:11434`).
- Fix: add `OLLAMA_HOST=0.0.0.0` to the LaunchAgent plist, then reload:
  - `PLIST=~/Library/LaunchAgents/homebrew.mxcl.ollama.plist` (back it up first)
  - `/usr/libexec/PlistBuddy -c "Add :EnvironmentVariables:OLLAMA_HOST string 0.0.0.0" "$PLIST"`
  - `launchctl unload "$PLIST" && launchctl load "$PLIST"`
- Verify it now shows `*:11434 (LISTEN)` and that the gateway can `curl http://<host-ip>:11434/api/version`.

## Qwen3 thinking-mode quirk (empty content)
- Qwen3 via Ollama's **OpenAI-compat** endpoint can put all tokens into hidden `reasoning` and return **empty `content`**. `chat_template_kwargs:{enable_thinking:false}` does NOT work through the compat layer, and `PARAMETER think false` in a Modelfile is rejected (`unknown parameter 'think'`).
- The working path is the **native** endpoint with the think flag: `POST /api/chat` with `{"model":"X","messages":[...],"stream":false,"think":false}` — returns clean `content`. In OpenClaw, set the model's `params.think="false"` (the ollama adapter sends it natively).
