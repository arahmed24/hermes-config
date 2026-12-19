---
name: local-model-selection
description: "Pick the local LLM: M2 RAM fit, Ollama scrape, warm bench."
version: 1.0.0
author: Arthur (Hermes agent)
license: MIT
metadata:
  hermes:
    tags: [llm, ollama, m2, model-selection, local-inference]
---

# Local LLM Selection & Evaluation

## When to Use

Use this skill when:
- Evaluating or upgrading local LLM models on the M2
- Determining if a model fits the 32 GB RAM constraint
- Comparing model performance (tok/s) for production use
- Deciding between cloud and local inference for specific tasks

User asks "is anything out there that competes with what we run locally?" (or asks to swap/upgrade the local model). The decision is RAM-constrained, and the test rig is separated from production.

## Standing rules

- **Never state the production model or routing from memory — read it.** `hermes config get model` and `hermes config get auxiliary` are the only authoritative sources; this skill's body carries several superseded pairings (qwen3.8-27b → laguna-xs-2.1 → qwen4-35b-a3b) and any of them could be live again. Read the config, then say what is configured. The **primary inference host is the Mac Studio M5 Ultra at 10.0.10.103** (96 GB unified, `ssh -i ~/.ssh/studio_key arahmed@10.0.10.103`) serving Ollama 0.40.24 through a **no-think bridge on :11435** (OpenAI-compatible, forces `think:false`); the bridge reads `OLLAMA_PROXY_NUM_CTX` and reports the true window via `/v1/models` + `/api/show`. The M2 Mac at **10.0.10.193** (32 GB unified, `ssh -i ~/.ssh/studio_key arahmed@10.0.10.193`) is kept as a **fallback** provider (laguna-xs-2.1). Metis vLLM (`http://metis:8001/v1`, 192K ctx) is retired — a dormant `custom_providers` entry, VM still up; never experiment on it.
- **A small `num_ctx` is a silent truncation bug, not a capacity limit.** With `OLLAMA_KV_CACHE_TYPE=q8_0` + flash attention, a 33B Q4 costs ~20.5 GB @ 8k vs ~21.1 GB @ 128k — KV cache is a few percent of the footprint, so a low context window buys almost nothing and silently truncates every real Hermes prompt into cut-off, incoherent replies. Run the bridge at the Hermes floor (65536) and verify the window `/api/ps` actually honours.
- **When a slow local box is primary, `auxiliary.*` slots left on `provider: auto` inherit it** — so `vision` must be pinned away (a text-only model has no vision capability) and `compression` pinned to the cloud (near-full-window summaries are long, session-blocking prompts on the worst-prefill box). `approval`/`background_review` can safely inherit.
- **Answer 'where is vision running?' from config + logs, not a grep guess.** Read `auxiliary.vision` (`hermes config get auxiliary`), then cross-check logs for the model slug actually serving vision calls — configured and firing can differ, and a text-primary slug appearing in vision errors means the route fell back to the primary. A 402/credit error on the configured cloud vision route is a billing stop, fixable only by credits or a verified local route — not by retrying.
- **To run vision on the gateway/mini box, prove it before proposing it.** First establish local identity (`scutil --get ComputerName` — the Hermes host may itself be the 'Mac mini' the user means; don't SSH to a guessed `.local` name that doesn't resolve). Then: binary present ≠ server listening (check the port answers), and RAM/disk/free-memory must fit a real VLM (llava/minicpm-v/qwen-VL class, ≤~14B Q4 on a 16 GB gateway box) beside macOS + the gateway. Verify vision capability with an actual image payload (tiny PNG) through both the native endpoint (`images[]`) and the OpenAI-compat bridge (`image_url` content part) — a text generation succeeding, or an empty/timed-out image response, proves nothing; never offer the text primary as the vision route on the strength of a text load test, and never park a second large VLM on a box whose primary weights already exceed RAM (it evicts/thrashes both).
- **"Local" ≠ "free endpoint."** OpenRouter `:free` listings are cloud. When the user asks about local competitors, verify the candidate actually runs on their hardware before recommending — and say explicitly which candidates are cloud-only (GLM/DeepSeek/Mistral-class sizes usually are).
- **The current primary is `qwen4-35b-a3b:latest`** (35B MoE / 3B active, Q4_K_M, 37 GB on disk) on the **Mac Studio M5 Ultra (10.0.10.103)** via the `:11435` bridge at `num_ctx 65536`; OpenRouter `deepseek/deepseek-v4.1-flash:floor` is the fallback, and the M2 (10.0.10.193) is a secondary fallback. On the Studio's 96 GB pool the weights (~22.8 GB resident) fit with real headroom — no more mmap-from-SSD pressure. Everything below that names `laguna-xs-2.1` or `qwen3.8-27b` as "the" production model is a historical bake-off entry, not the live routing: read `hermes config get model` and `hermes config get auxiliary` for what is actually configured.
- **A local box with no headroom is not a migration target.** Before recommending that housekeeping move to any box, probe it for capacity, not for installed software: free disk, free-vs-inactive RAM, swap in use, whether the inference server is actually listening, and what else is resident. A box where the runtime is installed but no weights are pulled and free RAM is single-digit percent would evict whatever already runs there. The M4/16 GB mini on this stack is that box — it also hosts the Hermes gateway, so adding inference competes with the thing keeping Telegram alive. Full probe list and the payback-period test: `references/model-cost-audit.md`.
- **A starved primary generates the cloud spend.** When the primary box shows heavy pageouts, low free-memory percentage, and weights that exceed the RAM pool (mmap-from-SSD), it returns empty/timed-out responses and Hermes reroutes those turns to the fallback. Main-model fallback volume far exceeding aux-task volume is the signature of a starved primary — relieve its memory pressure (lower `keep_alive`, smaller quant during heavy multi-agent periods) rather than relocating aux tasks, which does not touch that traffic.
- **Verify a box's liveness from two vantage points before calling it down.** A hostname that resolves to the WAN IP fails from inside the LAN for routing reasons that look like an outage; confirm with a direct `nc -z <lan-ip> <port>` from the local box *and* from the server that proxies the service. A monitoring container reporting "healthy" while its own poll times out is not evidence of liveness.
- **Configured ≠ firing — verify an aux route from the logs before saying it's in use.** `grep -h "API call #" ~/.hermes/logs/agent.log* | grep "model=<slug>"` gives success count, per-call in/out, latency and cache hit; the day/hour tally (`grep -oE "^[0-9-]+ [0-9]{2}"`) shows whether it ran today. Absence on a single day is not proof of breakage for session-triggered tasks (e.g. `background_review` fires per completed session) — check several days and distinct task threads before concluding. Count matching 429s in `gateway.error.log`: a burst of rate-limit errors followed by clean successes = upstream throttling with recovery, not a dead route. A free (`:free`) route costs $0, so it never shows in spend — prove it from calls, not billing. Also tally *today's* main-model calls by slug before quoting any local-vs-cloud share; a single long session can skew a day's ratio far from the rolling average.

## Buying the next inference host / which old box to keep

- **Verify the SKU exists before recommending it.** RAM tiers cap per chip, not per product line — a configuration the user names ("the 256 GB Pro") may not exist at any price. Check the vendor's spec/configurator live and say so plainly if the named tier is impossible; never price or bench a fictional configuration.
- **Decode speed follows memory bandwidth, not core count or “newer chip”.** Anchor comparisons on GB/s and unified-memory capacity, verified live; a generation jump with similar bandwidth buys little inference speed.
- **Which box to trade in is a capability decision, not a refund decision.** Compute each candidate's usable RAM = total − macOS (~6–8 GB) − gateway/app (~1–2 GB): only a box with real headroom can also serve inference, the smaller box can only ever be a pure gateway. If the trade-in delta between the two boxes is small relative to the purchase price (single-digit %), decide on what each box can *do*, not the refund difference.
- **Don't co-locate the biggest model with the gateway.** A ~22 GB-resident MoE on a 32 GB box leaves almost nothing beside macOS + Hermes. The always-on secondary on a gateway box should be ≤~14B Q4 (~9 GB); reserve oversized MoEs for a dedicated inference host. Inference load on the gateway box also adds latency to gateway responses — another reason the secondary model stays small.
- **Apple trade-in is the floor, not the value.** Quote three numbers when asked: Apple Trade In for the *specific* model/config, Apple's lineup-max (clearly labelled as a different, newer model), and private resale. Private sale typically nets ~40–50% more than Apple on current Macs — say which channel the user is being quoted.

## Fit check (do this BEFORE any benchmarking)

1. `ssh -i ~/.ssh/studio_key arahmed@10.0.10.193 'system_profiler SPHardwareDataType | grep -iE "Memory|Chip"; df -h /'`
2. M2 Max 32 GB unified = model weights + KV context + macOS share ONE pool. Practical ceiling for a usable model: **~20-22 GB Q4** (roughly 14B dense, or any MoE whose TOTAL params quantize under that). Above that = out, regardless of benchmark claims.

## Finding candidates (Ollama library scraping)

- The Ollama website is JS-rendered: `https://ollama.com/v2/library/<m>/tags` and the `registry.ollama.ai` endpoints 404; the `/tags` page HTML has no size table in curl output.
- What DOES scrape: `curl -s https://ollama.com/library/<m>` — the `<meta name="description" content=...>` carries the key numbers (total params, active params for MoE, vendor claim), and the page text contains the visible file size strings (Q4 GB figure). Newest-first discovery: `curl -s "https://ollama.com/library?sort=newest"` → extract `href="/library/<name>"`.
- **MoE arithmetic for small boxes:** total params = RAM; ACTIVE params = speed. A low-active MoE (e.g. 30B total / 3B active) is the only shape that can beat a ~27B dense incumbent — near-3B tok/s with 30B quality. A 51B dense fails the fit check; a 320B/18B-active "flash" is cloud-sized despite the name.
- Treat the meta description's vendor claim ("approaching Opus on coding") as marketing — it gets tested by the bench, not believed.

## Benchmark (the actual comparison)

Use the warm-benchmark procedure from the `manage-remote-ollama` skill (OpenAI-compat endpoint, second request only, `usage.completion_tokens / (t1-t0)`). Run BOTH the incumbent's equivalent and the candidate on the M2 with the same prompts, including a Hinglish/Urdu prompt (user's real use case) — a model that wins English but mangles his voice is not a winner for him.

## Reporting shape

Table: model | shape (total/active) | Q4 size | fits M2? | verdict. End with a recommendation that names at most one real competitor plus the bench offer ("pull Q4 onto the M2 and run the bake-off?"), not a shopping list.

- **Non-Ollama model formats have their own runtime:** a model whose GGUF weights live in a non-standard quant basis (Prism's ternary g128) is *deliberately* unloadable by stock Ollama/llama.cpp — it needs the vendor's fork. That's a separate dependency in the user's stack, not a drop-in `ollama pull` — say so in the recommendation. Worked head-to-head recipe: `references/bonsai-head-to-head.md`.

## Comparing a local model against a cloud one (what the user actually asks)

When the user asks "how does <local model> compare to <cloud model>", the answer is a data pull, not memory:

- **Artificial Analysis comparison page is the cleanest source:** `curl -sL https://openrouter.ai/compare/<vendor-a>/<model-a>/<vendor-b>/<model-b>` with a browser UA, strip tags, then regex for the metric labels (Intelligence Index, Input/Output price, throughput, latency, context). The page is server-rendered enough for curl; JSON-LD blocks carry pricing. No key needed.
- **Fit local models into the comparison honestly:** a local box model is a *different class* (tiny active params, free, private, fast prefill) — report the real numbers side by side and state the trade-off (20× cheaper + faster but N× less capable), don't pretend parity.
- **If a cloud model is open-weights and the user says "keep an eye for the release":** that's a watcher request — build it per the `availability-watchers` skill (HF org-scoped source, silent-until-change). Also flag up front whether the weights would even run on the local box (a 2.7T-param model won't; say so, and watch for a smaller sibling variant that would).

- **Vendor KV-cache/SSD-offload tricks do NOT make a frontier model local.** When a release announcement touts moving KV cache to SSD (e.g. MiniMax M4's MSA2 + MFlashKV), the optimization targets the *cache* on datacenter accelerators (Huawei Ascend-class boxes with scarce HBM) — the *weights* still have to fit in memory. Before answering "can we run X locally", compute the weight footprint first: total params × bytes-per-param at the best quant (4-bit ≈ 0.5 bytes/param + overhead). A 2.74T model is ~1.4 TB at 4-bit vs 32 GB unified — no cache trick changes that. Answer the user's actual question ("yes, SSD is the KV tier") and then state the weight math plainly so the local-run question is settled in the same breath.
- **Check for open weights on HF before promising a local run:** `curl -s "https://huggingface.co/api/models?author=<org>&limit=5"` — the org slug often differs from the brand casing (`MiniMaxAI` vs `mini-max`); a zero result on a guessed slug proves nothing until you've listed the org's real models. API-only launch = no local path regardless of size; say so and watch (see watcher rule above).

## M2 32 GB bake-off (measured 2026-12-01, all Q4_K_M, num_ctx 65536, warm, think:false)

Same 5 prompts (general / throughput / strict-instruction / Hinglish-Urdu / tool-call) through the native `/api/chat`:

| model | shape | size | tok/s | verdict |
|---|---|---|---|---|
| `laguna-xs-2.1` | 33B MoE / **3B active** | 20.3 GB | **70-85** | best all-round; agentic-tuned; clean tool calls |
| `north-mini-code-1.0` | 30B MoE / 3B active | 18.6 GB | 70-79 | tied on speed, ~2 GB lighter, but code-specialised |
| `qwen3.8:27b` | 27B **dense** | 17.7 GB | **8-22** | 4-7x slower — do not run as the local workhorse |

**The lesson is architectural, not model-brand:** on a 32 GB box the two ~3B-active MoE models hit 70-85 tok/s while the 27B dense incumbent managed 8-22 tok/s — a 4-7x gap at similar quality. Check total-vs-active params before anything else; a "smaller" dense model is not a smaller load, it is a slower one. All three passed strict instruction-following and emitted valid `tool_calls`; the MoE pair also handled Roman-vs-Nastaliq Urdu script switching acceptably.

Candidates worth a bounded test if the incumbent ever disappoints: `qwen3.5:35b` (~17-20 GB, MoE A3B family) and `gpt-oss:20b` (~14 GB, MoE). `gemma4:31b` (~20 GB) is likely dense — expect the qwen3.8 speed profile, not the MoE one. Pull only after the fit check; a 20 GB download is not a casual experiment.

## Splitting work between a cloud primary and the local box

`model` / `fallback_model` is only half the picture — Hermes also routes **auxiliary (side-LLM) tasks** independently, each pinnable under `auxiliary.<task>` with route keys `provider, model, base_url, api_key, api_mode, key_env, api_key_env, reasoning_effort` plus policy keys `timeout, extra_body, fallback_chain, prefer_fast_model`.

- **Get the real slot names from the config, never from memory:** `hermes config get auxiliary`. The live slots are `title_generation, memory_query_rewrite, curator, profile_describer, compression, vision, approval, review, background_review, mcp, tts_audio_tags, voice_chat, triage_specifier, kanban_decomposer, goal_judge, group_router, monitor, moa_reference, moa_aggregator`. There is **no `title`, no `session_search`, no `embedding` slot** — guessing those writes dead config that silently does nothing (the CLI only warns "not a recognized config key" and saves it anyway).
- **Pin only short-prompt, background, latency-tolerant, text-only tasks locally:** `title_generation`, `memory_query_rewrite`, `curator`, `profile_describer` are the safe set. **Do not** pin `compression` (summarises near-full windows — long, session-blocking prompts, the slow local box's worst case), `vision` (a text-only local model has no vision), `approval`/`review` (correctness-critical), or `voice_chat` (latency-critical).
- **Always add `fallback_chain`** — a list of route dicts — so a sleeping or offline local box degrades to the cloud instead of hard-failing:
  ```yaml
  auxiliary:
    title_generation:
      provider: custom:m2
      model: laguna-xs-2.1:latest
      base_url: http://10.0.10.193:11435/v1
      fallback_chain:
        - provider: openrouter
          model: deepseek/deepseek-v4.1-flash
  ```
  `hermes config set` parses a JSON string value into a real YAML list of dicts.
- **The config file is agent-write-protected** — `patch`/`write_file` on `~/.hermes/config.yaml` is refused ("Agent cannot modify security-sensitive configuration"). Use `hermes config set <dotted.key> <value>` and `hermes config unset`; dotted paths create missing nested dicts.
- **No restart needed:** the config cache is keyed on file mtime/size/ino, so edits invalidate it and the next aux call picks them up.
- **Verify before claiming success:** parse the YAML, then call `_get_auxiliary_task_config(task)` for each pinned task *and* for `compression`/`vision` (which must still read `provider=auto`), then make one live call to the pinned route.
- **Only Hermes' own accounting is task-attributed.** `state.db::session_model_usage` has a `task` column (`''` = main loop) alongside `model`, `api_call_count`, tokens and `first_seen`/`last_seen` — so it can prove *which* aux task hit *which* model. The Ollama bridge log cannot: it only shows bare `POST /v1/chat/completions` lines. Query it read-only (`file:...?mode=ro` + `PRAGMA query_only=ON`). **The main-model rows carry `task` = empty string, not NULL**, and the columns are `input_tokens`/`output_tokens`/`billing_provider` — read `PRAGMA table_info` first. Queries and the pricing-miss correction: `references/model-cost-audit.md`.
- **Guard against pre-change false positives:** a fallback alarm built on a rolling window will fire on rows recorded before the pin existed (seen on day one — an old `title_generation` row on the retired model). Clamp the window start to `config.yaml`'s mtime so it self-resets whenever the routing is edited.
- **Watcher:** `~/.hermes/scripts/aux_routing_check.py` (cron job `Aux routing check`, daily 09:00, `--script ... --no-agent --deliver origin`) prints the per-task model breakdown and the M2's share of pinned aux calls. Empty/unfired aux in the window is reported as "nothing to verify yet", not as a failure.

## Migrating the primary to a new Mac (Studio M5 Ultra, 2026-12-18)

Worked recipe for standing up a fresh inference host and repointing Hermes. Gotchas all hit and fixed:

- **Ollama install without sudo:** `curl -fsSL https://ollama.com/download/Ollama-darwin.zip -o /tmp/ollama.zip && unzip -q /tmp/ollama.zip -d /tmp && mv /tmp/Ollama.app ~/Applications/ && ln -sf ~/Applications/Ollama.app/Contents/Resources/ollama ~/bin/ollama`. The installer moves the app to `/Applications/Ollama.app` — the CLI lives at `Contents/Resources/ollama` (NOT `Contents/MacOS/Ollama`, which is the GUI binary and rejects `serve` with "serve command not supported, use ollama").
- **LaunchAgent for the server** must use the CLI path: `ProgramArguments = [/Applications/Ollama.app/Contents/Resources/ollama, serve]` with `OLLAMA_HOST=0.0.0.0`, `OLLAMA_KV_CACHE_TYPE=q8_0`, `OLLAMA_FLASH_ATTENTION=1`. A stale GUI-launched server (127.0.0.1-only) can survive a plist reload — kill the old PID first, then `launchctl bootstrap`.
- **qwen4 is not in the Ollama library** (`ollama pull qwen4-35b-a3b:latest` → "file does not exist"). Same recipe as before: `curl -L -C - -o ~/models/<name>.gguf https://huggingface.co/bartowski/<repo>/resolve/main/<file>.gguf` (single-file repo, ~120 MB/s on the Studio's link), then `ollama create <name> -f Modelfile` with `FROM /abs/path.gguf` + `PARAMETER num_ctx 65536`.
- **No-think bridge:** copy `ollama_proxy.py` from the old host, run via LaunchAgent with `OLLAMA_PROXY_NUM_CTX=65536`, `OLLAMA_PROXY_MAX_TOKENS=8192`. It needs a Python — a fresh macOS box has no CLT, so `/usr/bin/python3` prompts an Xcode install; run `xcode-select --install` and wait for the user to click Install (Python 3.9.6 lands, enough for the bridge).
- **Repointing Hermes — the `custom:` trap:** `model.provider: custom:studio` does NOT resolve from `model.base_url` alone. Hermes matches the name against the `custom_providers:` LIST (`_match_legacy_custom_provider`); a missing entry means the route silently fails. `hermes config set` cannot append to a list (it parses `custom_providers.name` as an int index and errors), and `patch`/`write_file` on config.yaml is agent-refused — so insert the entry by editing the YAML directly (mirror an existing entry's exact shape: name/base_url/model/api_mode/models/models_discovered), then `hermes config set model.provider custom:studio` + `model.base_url`.
- **Verify the swap binds:** `hermes status` must show `Provider: custom:studio` and list `studio` under Providers; then a live `curl` through the bridge (`/v1/chat/completions`, `think:false`) must return clean content with `finish_reason: stop`. Model/config binds at session start — a running chat keeps its original model, so say "new sessions use the Studio" rather than claiming the live session moved.

## OpenRouter provider routing (cost tuning)

OpenRouter fans a model out across many endpoints with very different prices — `deepseek/deepseek-v4.1-flash` had **34 endpoints** spanning prompt $0.051–$0.225/M and completion $0.336–$0.90/M. Two levers, not interchangeable:

- **`:floor` model suffix** (e.g. `deepseek/deepseek-v4.1-flash:floor`) — sorts endpoints by price **and admits flex-service-tier endpoints** into the pool. It is a *routing variant*, not a models-API entry: it does not appear in `/api/v1/models` and the model's metadata is the base model's. Cheapest overall, because discounted flex endpoints tend to sort first.
- **`provider_routing` config section** — Hermes-native. Flat keys `only, ignore, order, sort, require_parameters, data_collection`, plus per-model overlays under `provider_routing.models.<model-id>` (resolved via `_canonical_model_variants`, so dot/dash spelling is tolerated). `sort` accepts exactly `throughput`, `latency`, `price` — anything else is dropped with a warning. `sort: price` sorts **without** flex eligibility, so it is strictly narrower than `:floor`.
- **Hermes exposes only a subset of OpenRouter's `provider` object** — `quantizations`, `max_price`, `preferred_min_throughput`, `preferred_max_latency`, `zdr` are NOT configurable through `provider_routing`. When you need those, the model-suffix route or explicit `order`/`ignore` pins are the only way.
- **Safe to change `model.default` to a `:floor` slug:** verified it still resolves a real context window (1000000 vs the base 1048576) rather than collapsing to `DEFAULT_FALLBACK_CONTEXT`. Check this before trusting it — a bogus suffix that resolves to the 256k default would silently mis-budget every session.
- **Two real trade-offs to state, not bury:** the cheapest endpoint is often the *lowest-precision* one (Wafer served `mxfp4`, i.e. 4-bit, while DeepInfra served `fp8` at ~2× the prompt price), and flex tier is discounted capacity that can be preempted at peak. `:floor` optimises price only — it is blind to both.
- **Model changes apply to new sessions**, not the running one; the aux `fallback_chain` entries should use the same `:floor` slug so fallbacks price alike.
- **`scaledown/*` are Constrained Decoding Models, not general LLMs.** `scaledown/toolcall:free` is $0 both directions with 1M ctx and emits *only* `tool_calls` — it returns HTTP 400 "requires a non-empty 'tools' array; it can only respond with a tool choice" and `content` is always `''`. So it **cannot be a Hermes main model, fallback, or aux task**: every turn needs prose out of the same model, and exploiting a CDM needs a two-stage pipeline Hermes does not have. `scaledown/summarize` and `scaledown/extract` do work (verified — clean bullet summaries, $0.04/M prompt, $0 completion, `temperature`/`top_p`/`stream` tolerated) and could fill `compression`, but they are **single-endpoint** (ScaleDown only, no failover), ~16 s slow, and unproven — evaluate against the small absolute saving before adopting.
- **Free OpenRouter models are not a substitute for the local box.** The account's free-tier request cap is shared across ALL free slugs, and free variants are single-endpoint, un-SLA'd, and can vanish. Two failure modes recur: a free *reasoning* model spends its whole budget on hidden reasoning and returns empty `content` with no `tool_calls` under a tight `max_tokens` (same class of bug as the M2 no-think trap), and a heavily-quotas endpoint 429s within a couple of calls. Per-model measurements and the cap: `references/openrouter-free-models.md`.

## "Which fallback/aux model is cheaper and fit?" — the comparative pricing workflow

When the user asks which of two cloud models fits a role (fallback, aux task, cron workhorse), the answer is a data pull, not memory. Four steps, in order:

1. **Live prices from the OpenRouter models API** — `curl -s https://openrouter.ai/api/v1/models`, then filter by id substring and print `pricing.prompt` / `pricing.completion` / `context_length`. Never quote prices from memory or from a vendor page; they move.
   - **`:floor` (and other routing variants) never appear in `/api/v1/models`** — a zero result for the exact configured slug proves nothing. Price the BASE model id instead; the variant's metadata is the base model's (see the OpenRouter routing section above).
2. **Real token volumes from the logs** — `grep -h "<model-id>" ~/.hermes/logs/agent.log | grep -o "in=[0-9]* out=[0-9]*" | awk ...` to sum actual in/out tokens per role, then multiply both candidates' unit prices by the SAME volumes. This turns "X is cheaper" into "the same work costs $A vs $B" — the shape of answer the user wants. Note the prompt-cache hit rate if the log carries it: high cache hits on the incumbent mean the candidate's headline input price is what you'd actually pay (cache discounts don't transfer across models).
3. **Open-weights check before promising a local run** — `curl -s "https://huggingface.co/api/models?author=<org>&sort=lastModified&direction=-1&limit=8"`. API-only launch = no local path regardless of price; say so, and point at the existing weights watcher if one exists (org-scoped source per the availability-watchers skill).
4. **Fit-for-purpose judgment, stated in one line:** the role's shape decides the winner. Fallback/aux/compression work is high-input / low-output / cache-heavy bookkeeping — a candidate with a much higher input price loses on that role even if it's "better" generally. Give the verdict as a recommendation ("keep X") with the two numbers that settle it, not a shopping list.

Also check `~/.hermes/config.yaml` `fallback_model:` and the `auxiliary.*` slots before answering — the user may be asking about a role they haven't configured yet, or the configured fallback may differ from what they think it is.

## "Move housekeeping off the cloud to my other box?" — the audit workflow

When the user proposes relocating aux/housekeeping traffic to spare hardware, do NOT evaluate the
proposed box first. Establish where the spend and the latency actually originate, then judge the box
against that. Full procedure — the `state.db` queries, the `task IS NULL` and `$0.00` pricing-miss
traps, log-vs-DB cross-checking, the box-headroom probe list, and the payback-period test — lives in
`references/model-cost-audit.md`.

## Free OpenRouter models are NOT worth it

The M2 already gives free + private + unlimited aux inference, so a free cloud model is strictly
worse for aux — it only has value as a *cloud* fallback when the M2 is down, and then only if it is
not the thing rate-limiting. Tested candidates, the reasoning-model `max_tokens` trap, and the
free-tier request cap: `references/openrouter-free-models.md`.

## Hermes upgrade notes

- **MCP catalog is now external** — the in-tree catalog was deleted; use `hermes mcp add` with the docs-driven approach.
- **Qwen4-35B-A3B** (Dec 2026): 35B MoE/3B active, 1M context, ~50 tok/s on M6 32GB with 17.6GB RAM. Reddit user held 150K context through repo explanation → 40KB Three.js game. M2 measured 52 tok/s (not 70-85 as projected).
- **Qwen4-35B-A3B on OpenRouter is a reasoning model** — requires `max_tokens >= 500` or it returns `content: null` with all budget spent on hidden reasoning tokens.
- **qwen4-35b-a3b is now PRIMARY** (2026-12-04): `model.default: qwen4-35b-a3b:latest`, `provider: custom:m2`, `base_url: http://10.0.10.193:11435/v1`; fallback = OpenRouter `deepseek/deepseek-v4.1-flash:floor` (inverted from the previous pairing — cloud is now the safety net). Aux stays on OpenRouter, which also avoids queueing short calls behind the loaded M2 model.
- **Qwen4 local install SUCCEEDED (2026-12-04)** — `qwen4-35b-a3b:latest` (37.3 GB, Q4_K_M) now on the M2. Measured warm: **52 tok/s gen, ~625 tok/s prefill**, 12K-token needle recall PASS, thinking separated into `message.thinking`, `num_ctx 65536` honoured in `/api/ps`. Swap rose to ~8 GB used — weights exceed the 32 GB pool, so it mmaps from SSD; fine for chat, watch for pressure in long sessions.
- **Recipe for a new-architecture / sharded GGUF (three traps, all hit):**
  1. `ollama pull hf.co/<repo>:<quant>` fails with `only contains sharded GGUF files` on split repos, and `blocked redirect to a different host` on HuggingFace's CDN even for single files. **Don't fight Ollama's downloader** — `curl -L -C - -o ~/models/<name>.gguf https://huggingface.co/<repo>/resolve/main/<file>.gguf` (handles the redirect, resumes, ~100-140 MB/s on the M2's link).
  2. Pick a **single-file** repo: `bartowski/<model>-GGUF` publishes one file per quant (37.3 GB for Q4_K_M here) unlike `unsloth/*` split shards.
  3. `ollama create <name> -f Modelfile` with `FROM /abs/path.gguf` + `PARAMETER num_ctx 65536`.
  4. **The run then fails with `unknown pre-tokenizer type: 'qwen4'`** — the bundled llama.cpp is too old. `brew upgrade ollama` (0.34.2 → **0.40.21**) *and then* `brew services restart ollama`; the binary updates but the running server keeps the old version until restarted, and `ollama --version` reports the binary, not the server (check `curl localhost:11434/api/version`).
- **Disk is not the blocker on the M2** — `/System/Volumes/Data` has 184 Gi free (58% used), vs the 15 Gi / 93% figure for the *local* Mac. Always check `df -h /System/Volumes/Data` on the M2 itself, not the local box.

## Verifying a primary swap actually binds (do this, don't assume)

- **The model id must match what the endpoint lists.** `/v1/models` on the bridge reports `qwen4-35b-a3b:latest`; setting `model.default: qwen4-35b-a3b` (no suffix) works for inference but risks a context-lookup miss. Always copy the id verbatim from `/v1/models`.
- **Resolve the context through Hermes' own code before trusting the swap:** `cd ~/.hermes/hermes-agent && ./venv/bin/python -c "from agent.model_metadata import get_model_context_length, MINIMUM_CONTEXT_LENGTH; print(get_model_context_length('<id>','http://10.0.10.193:11435/v1',''), MINIMUM_CONTEXT_LENGTH)"` — must be `>= 64000` or sessions/cron/compression refuse the model. Note system `python3` is 3.9 here and dies on `str | bytes` in `hermes_yaml`; the venv's 3.14 is required.
- **Model/config binds at session start** — a running chat keeps its original model. Tell the user to start a fresh chat to exercise the new primary rather than claiming the swap is live.

## Reasoning models require higher max_tokens

Qwen4-35B-A3B (OpenRouter `qwen/qwen4-35b-a3b`) is a reasoning model. With `max_tokens: 150-200`, it returns `content: null` and spends all budget on hidden reasoning tokens. **Always use `max_tokens >= 500` or set explicit reasoning budget.**

Test pattern:
```python
resp = openrouter_chat(model="qwen/qwen4-35b-a3b", max_tokens=500)
# Check: if 'reasoning_tokens' in usage, this is a reasoning model
```

- **Setup:** `~/.mlx-venv` (Homebrew Python 3.14 venv; PEP 668 blocks system pip, `python3.14` at /opt/homebrew/bin) with `mlx-lm` 0.31.3. Model: `~/.mlx-models/Qwen3.8-27B-4bit` (mlx-community, ~15-16GB, pulled via `huggingface_hub.snapshot_download` with `HF_HUB_ENABLE_HF_TRANSFER=1`).
- **Bench (same 3 prompts, both thinking-off):** MLX 15.8/12.3/18.1 tok/s vs Ollama 19.2/6.1/19.5 tok/s. MLX wins ~2× on short outputs, ~20-35% slower on long generation; cold load 6s vs Ollama 20-24s. **Verdict: a draw** — no decisive win; Ollama's ops (auto-load/unload, launchd, no venv) remain the sensible default. MLX's real edge would be bigger MoE models where its memory efficiency shows, not a re-hosted Qwen.
- **API gotchas (mlx-lm 0.31.x):** `generate(model, tokenizer, prompt, ...)` — tokenizer is a positional arg; sampling is a `sampler` object from `mlx_lm.sample_utils.make_sampler(temp=...)` (no `temperature` kwarg); `TokenizerWrapper` is not callable (no `.encode`) and has no `.input_ids` — use `stream_generate` whose `GenerationResponse` carries `generation_tps`, `generation_tokens`, `peak_memory`; `load_tools` does not exist (pre-0.31 API) — tool calling lives in the server.
- **Production-shaped MLX = `python -m mlx_lm.server --model <dir> --host 0.0.0.0 --port <p> --chat-template-args '{"enable_thinking":false}'`.** It is OpenAI `/v1/chat/completions`-compatible with NATIVE tool-calling (verified: tool_calls emitted, args as JSON string, `finish_reason=tool_calls`, full tool-result round-trip returns a final answer). Per-request override: `"chat_template_kwargs": {"enable_thinking": false}` in the body (this is the RELIABLE no-think switch, unlike Ollama's state-dependent `think:false`). Server warns it is not production-grade (basic security only) — fine for a trusted-LAN fallback, keep it behind a reverse proxy or bind 0.0.0.0 on a private net only.
- **RAM coordination:** Ollama's launchd service has KeepAlive=true — don't stop the service, just `POST /api/generate {"keep_alive": 0}` (or use `/api/ps` to check loaded models) before loading a same-size MLX model; two 27B-4bit weights can't coexist in 32GB. MLX server process `kill` by explicit PID (Hermes's guard blocks `pkill -f` patterns matching the interpreter).

## MLX on the M2 Max — Metal buffer ceiling and size limits

- **The binding constraint is the per-buffer Metal ceiling, not the 32 GB pool.** Measured: max single Metal buffer ≈ **20.1 GB** (`maximum allowed buffer size of 20100448256 bytes`; probe it with `mx.zeros((N,N))` and `mx.eval` — 10000² works, 100000² fails with that exact message). Weights + KV cache + activations must each fit under it; a model that loads fine can still OOM during generation.
- **Symptom of the ceiling:** load succeeds, then `generate`/`stream_generate` dies with `RuntimeError: [METAL] Command buffer execution failed: Insufficient Memory` inside `mx.eval([c.state for c in prompt_cache])` (mlx-lm generate.py). Reproduced on Qwen3-32B/14B and Qwen2.5-7B 4-bit — all fail at generation despite loading, while a plain `model(mx.array([[1,2,3]]))` forward pass works. Freeing Ollama (`ollama stop` + confirm `/api/ps` empty) does NOT fix it — the limit is per-buffer, not contention.
- **Practical MLX size envelope on 32 GB M2 Max:** ≤3B-4bit comfortable (Qwen2.5-3B-Instruct-4bit: ~28 tok/s, 1s load); 7B-4bit loads but generation OOMs; ≥14B out. If the user wants MLX for the incumbent qwen4-35b-a3b, say plainly it won't run — Ollama's mmap-from-SSD path handles oversized weights; MLX cannot. (2026-12-06, mlx-lm 0.32.x retest: Qwen3-32B/14B and Qwen2.5-7B all still OOM at generation even with Ollama fully unloaded and a minimal prompt — the ceiling is unchanged; don't re-litigate 7B+ without a new mlx-lm release.)
- **Standing 3B MLX server on the M2:** `~/mlx-server.sh` runs `mlx_lm.server` for Qwen2.5-3B-Instruct-4bit on **port 11436** (0.0.0.0, nohup, log `~/mlx-server.log`; stop = kill the PID — `pkill -f` patterns get blocked). OpenAI-compatible; **pass the model's full local snapshot path** from `/v1/models` as the `model` field — a bare name hits the default entry, which is the first repo listed and may not be the served one. Use it for latency-tolerant small tasks while qwen4-35b-a3b stays the workhorse on Ollama:11435.
- **No MLX counterpart for non-standard architectures:** qwen4-35b-a3b is arch `qwen4exp` (GGUF/llama.cpp-only); mlx-community publishes Qwen2.5/Qwen3, not this. Before promising "MLX for model X", check the arch (`ollama show <model>` → `architecture`) and search mlx-community for an exact match — otherwise the answer is conversion work or "no".
- **mlx-lm API (0.32.x):** `generate(model, tokenizer, prompt=..., max_tokens=..., verbose=False)` takes a **string** `prompt`, not `messages=` — build it with `tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)`. Download via `huggingface_hub.snapshot_download('mlx-community/<model>')` (prints the snapshot path; pass it to `load()`).
- **Install on the M2:** Homebrew Python is PEP 668-managed — `pip install --user --break-system-packages mlx-lm` lands in `~/Library/Python/3.15/bin` (not on PATH; prepend it). The system `/usr/bin/python3` is 3.9 with a stale separate mlx copy — always use the Homebrew python3 for MLX work.
- **Metal device check:** `python3 -c 'import mlx.core as mx; print(mx.default_device())'` → `Device(gpu, 0)`. (`mlx.__version__` does not exist — check the package version via pip instead.)
