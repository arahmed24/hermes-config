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

## Health check: a dead port is not a dead host

When asked "is the model working / can you reach the box", walk the ladder in order and report each rung — never conclude "down" from one failed port.

1. `ping -c 2 -W 2000 <ip>` — ICMP blocked is common and proves little on its own; still record the loss %. **First record the prober's and target's subnets** — if they sit on different VLANs/bridges, ping/SSH failures and an empty local ARP are expected inter-VLAN blocking, not sleep/power. Probe from the gateway or a same-VLAN host (`ip -4 neigh`, DHCP lease) before concluding anything about the host; see `unifi-network-ops` § "Unreachable host: VLAN isolation vs sleep/power".
2. `ssh -i <key> -o ConnectTimeout=8 <user>@<ip> 'echo SSH_OK'` — the definitive host-is-alive check.
3. **From the host:** `curl -s -m 8 http://127.0.0.1:11434/api/tags`.
4. **From the gateway/LAN:** `curl -s -m 8 -w '\nHTTP:%{http_code}' http://<ip>:11434/api/tags`.
5. Generation smoke test on whichever port answers.

- **`HTTP:000` from the LAN is a routing/path problem, not an outage.** A host can answer SSH and `127.0.0.1:11434` and still return 000 on `<ip>:11434` because the daemon is bound to loopback. Before saying "it's down", re-test on the bridge port (e.g. `11435`) and confirm with `lsof -nP -iTCP:11434 -sTCP:LISTEN` on the host.
- **A running `llama-server` child process is not proof the API is reachable** — `ps aux | grep ollama` showing the model runner only means a model is loaded. The listener is the thing that matters.
- **Distinguish the daemon port from the bridge port in your report.** One port may be loopback-only and the other LAN-open; naming the wrong one sends the user to a URL that will never answer.
- A cold first generation can take ~30 s of weight loading while the request still succeeds — report it as warm-up, not as a failure. `load_duration` in the response body quantifies it.
- **Probing `ollama ps` over SSH from a script: use the absolute binary path** (`/opt/homebrew/bin/ollama ps`). Non-interactive SSH PATH is only `/usr/bin:/bin:/usr/sbin:/sbin`, so bare `ollama` returns rc 127 and a health probe silently reports model-state `unknown` forever — a flaky token that pollutes any digest built on it. Same PATH trap as the pull case above; verify the probe by running it directly over SSH before trusting its output token.

## Make the host reachable from the gateway (network binding)
- Ollama on a remote Mac **defaults to `127.0.0.1`** — the gateway/mini gets `Connection refused` even though ping works. Diagnose with `lsof -nP -iTCP:11434 -sTCP:LISTEN` (it shows `127.0.0.1:11434`).
- Fix: add `OLLAMA_HOST=0.0.0.0` to the LaunchAgent plist, then reload:
  - `PLIST=~/Library/LaunchAgents/homebrew.mxcl.ollama.plist` (back it up first)
  - `/usr/libexec/PlistBuddy -c "Add :EnvironmentVariables:OLLAMA_HOST string 0.0.0.0" "$PLIST"`
  - `launchctl unload "$PLIST" && launchctl load "$PLIST"`
- Verify it now shows `*:11434 (LISTEN)` and that the gateway can `curl http://<host-ip>:11434/api/version`.

## macOS 26 Local Network privacy: Python can't reach the local /24 (EHOSTUNREACH)

Symptom: Hermes' model calls to a LAN host fail with `APIConnectionError: Connection error.` / `ConnectError: [Errno 65] No route to host` while `curl` to the same URL returns 200 from the same machine. The host is fine; the **client's interpreter** is blocked.

- **Diagnose by interleaving probes in the same second:** `/usr/bin/curl`, `/usr/bin/nc -vz`, `ssh`, and `perl -MSocket` connect fine, while *every* Python (`/usr/bin/python3`, Homebrew, the Hermes 3.14 runtime) fails with `EHOSTUNREACH` in 0.00 s. Raw `socket.create_connection` **and** UDP `sendto` both fail, so it is not httpx or keep-alive. It is deterministic per binary, so retrying the request never helps.
- **Scope is the subnet, not the host:** Python reaches `127.0.0.1`, its own IP, other VLANs (e.g. `192.168.1.x`) and the internet, but *every* address in its own `/24` fails instantly — instant failure means local policy refusal (macOS **Local Network** privacy), whereas a real outage times out or takes an ICMP round trip.
- **Why curl works and Python doesn't:** the gate exempts sealed platform binaries (`curl`, `nc`, `ssh`, `perl`, `bash`) and gates everything else — Command Line Tools Python lives outside the sealed system volume, so it counts as third-party. Do not treat a passing `curl` health check as proof the gateway can use the endpoint.
- **It appears right after a host move.** If the Hermes host used to sit on another subnet, the model box was a *routed* destination (allowed); once the host joins the model box's own `/24` it becomes "local network" and gets gated. First model failures land within minutes of the migration.
- **Workaround that needs no GUI:** relay through a permitted platform binary. A tiny Perl TCP forwarder (`ollama-proxy/tcp_forward.pl <lport> <dest-host> <dport>`, fork-per-connection) bound to `127.0.0.1` works because loopback is never gated: `11436 -> <model-host>:11435`, run as a LaunchAgent with `KeepAlive`. Point the provider's `base_url` at `http://127.0.0.1:<lport>/v1`, then prove it end-to-end with a one-shot `hermes -z "reply OK"` — a config edit alone is not proof.
- **Clean fix if the user prefers:** System Settings -> Privacy & Security -> Local Network -> enable the Hermes/terminal app, then the relay is unnecessary.
- **`hermes config set` is the only sanctioned way to change the provider URL** — file tools refuse to write `config.yaml`. It accepts dotted list indices: `hermes config set custom_providers.1.base_url http://127.0.0.1:11436/v1`. Read back with `hermes config get custom_providers`.
- **`hermes` CLI dies under `/usr/bin/python3`** (`TypeError: unsupported operand type(s) for |`) — invoke it with the runtime interpreter: `~/.hermes/tools/python-3.14*/bin/python3 ~/.hermes/hermes-agent/hermes ...`.

## Diagnose 'slow/hung but responding': memory-pressure ladder

A model that still generates can be thrashing. Read these together before blaming the model or the network:

1. `vm_stat` — wired pages and compressor occupancy vs total RAM; near-zero free pages + large wired = weights+KV pinned.
2. `sysctl vm.swapusage` — swap >~80% used on a weights-exceed-RAM model = mmap-from-SSD thrash, not a crash.
3. `ps aux | sort -k6 -nr | head` — the single `llama-server` RSS confirms the resident footprint (compare to the disk size of the quant: RSS << weights means page-in from SSD on every token).
4. `curl -s http://127.0.0.1:11434/api/ps` — what is actually loaded, and the `context_length` the running server honours.
5. Check the running `llama-server` args (`ps`/`pgrep -fl llama-server`) for the actual `-c` window — it can disagree with the bridge's configured/default `num_ctx` (e.g. bridge default 32768 vs server launched at 65536). Report the honoured window, not the assumed one.
6. `uptime` load average — sustained load >> cores with a generating model points at page-fault churn.

Report shape: 'up and generating, but memory-starved' with the five numbers (resident, swap used/total, wired, honoured ctx, load). Remedies touch pressure, not routing: lower `keep_alive`/ctx, unload idle models, or use a quant whose total size fits the unified pool — do not add a second large model beside an already-oversized resident one.

## Qwen3 thinking-mode quirk (empty content)
- Qwen3 via Ollama's **OpenAI-compat** endpoint can put all tokens into hidden `reasoning` and return **empty `content`**. `chat_template_kwargs:{enable_thinking:false}` does NOT work through the compat layer, and `PARAMETER think false` in a Modelfile is rejected (`unknown parameter 'think'`).
- The working path is the **native** endpoint with the think flag: `POST /api/chat` with `{"model":"X","messages":[...],"stream":false,"think":false}` — returns clean `content`. In OpenClaw, set the model's `params.think="false"` (the ollama adapter sends it natively).

## Silent context truncation ("replies cut off / don't make sense")

**Ollama advertises the ARCHITECTURE maximum context, not the runtime window.** `/api/tags` and `/api/show` report `*.context_length` = e.g. 262144 for a model actually being served at `num_ctx=8192`. Any client that budgets from that number builds prompts the server then **silently drops** — no error, no warning — and the model loses its system prompt mid-conversation. Symptom is exactly "responses cut off or incoherent."

- **Diagnose:** send an oversized prompt with a canary instruction ("end every reply with ZQ7END") and compare the response's `prompt_eval_count` against the prompt's real size. If `prompt_eval_count` is far below the estimate, truncation is happening. `prompt_eval_count` is post-truncation, so it is the tell, not the input size.
- **Never infer the usable window from Ollama's metadata.** Set it explicitly per deployment.
- **Cost on Apple Silicon is small:** with `OLLAMA_KV_CACHE_TYPE=q8_0` + `OLLAMA_FLASH_ATTENTION=1`, a 33B Q4 model measured **20.46 GB @ 8k ctx vs 21.07 GB @ 128k ctx** on a 32 GB M2 Max — roughly +0.6 GB for 16× the window. Do not default to 8k out of memory fear; measure with `/api/ps` (`size` field) per context size.
- **Hermes interop floor:** Hermes refuses models below `MINIMUM_CONTEXT_LENGTH = 64_000` (sessions, compression, aux summariser all enforce it), and resolves context length from `<base_url>/models` — so an OpenAI-compat bridge must return a truthful `context_length` per entry, and `num_ctx` must be **>= 65536** or the model is rejected outright. It also keeps a `DEFAULT_CONTEXT_LENGTHS` table with hardcoded per-model values (e.g. `laguna-xs-2.1: 262144`) that overstates local reality; the `~/.hermes/context_length_cache.yaml` entry and the endpoint's own `/models` response both need fixing, not just one.
- **Generation must also be clamped:** if the client's `max_tokens` equals or exceeds `num_ctx`, a long prompt leaves no room to answer. Clamp `num_predict` to `num_ctx - estimated_prompt` with a floor, and log it.

## The no-think bridge (`ollama_proxy.py`)

When a local Ollama host fronts Hermes, a small Python bridge on a second port (`11435` -> `11434`) exposes OpenAI `/v1/chat/completions` and translates to native `/api/chat` with `think:false`. Two things it must get right: the `num_ctx` it injects (see truncation above — read it from an env var like `OLLAMA_PROXY_NUM_CTX`, never hardcode 8192), and intercepting `/api/show` so the advertised `context_length` matches the real window instead of the architecture max. Config lives in the LaunchAgent (`ai.ollama.nothink.plist`) under `EnvironmentVariables`; reload with `launchctl unload/load`.
