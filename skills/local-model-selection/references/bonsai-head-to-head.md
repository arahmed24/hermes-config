# PrismML Ternary Bonsai 2 27B — local head-to-head (M2 Max, Prism fork)

When the candidate is a **non-Ollama model** (e.g. Prism's ternary Bonsai 2 27B — a ~1.75-bit ternary quant of Qwen3.8-27B, 5.95 GB, OpenRouter `prism-ml/ternary-bonsai-2-27b`, HF `prism-ml/Ternary-Bonsai-2-27B-gguf`), it does NOT fit the Ollama pull path — stock Ollama and stock llama.cpp **refuse to load the GGUF** (the ternary weights are stored in a Hadamard-rotated basis; `ollama create` fails with `output.weight size overflow` and no flag works). It needs the vendor's own llama.cpp fork.

## Running it on the M2 (10.0.10.193)

1. `git clone https://github.com/PrismML-Eng/Bonsai-demo /tmp/Bonsai-demo && cd /tmp/Bonsai-demo && ./setup.sh` — setup pulls the prebuilt Metal llama.cpp-fork binary (`bin/mac/`) and the GGUFs. No Xcode needed (the MLX route would need the full toolchain; skip it).
2. `./scripts/start_llama_server.sh` → OpenAI-compatible server on **127.0.0.1:8080** (log to a file). The fork's `start_llama_server.sh` ships with **aggressive defaults (32K ctx, 4 parallel slots, vision) that OOM-crash a 32 GB box** — start conservative: `--ctx-size 8192 --parallel 1 -np 1`, keep the vision server offloaded to RAM. Reuse the 5-prompt battery below at the same endpoint.

## Benchmark protocol (same discipline as the Ollama bench)

- **Non-streaming** calls (`stream:false`) — streaming parse breaks after the first request in a loop, and cold-load time pollutes the tok/s figure.
- **Warmup request per model first**, then the timed battery: (1) arithmetic word problem, (2) two-level function composition, (3) Python function with one-liner + doctest, (4) **Hinglish/Urdu voice test** (the user's real use case — compare character, not just correctness), (5) agentic tool-call → expect strict JSON `name`/`arguments`.
- **Thinking-model budget:** Qwen3.8 and Bonsai both think by default — the model spends output tokens on hidden reasoning, so a small `max_tokens` comes back with **empty `content`** (seen: 1,631 thinking tokens against a 500 budget). Use `max_tokens` ≥ 2500 for the battery; the OpenAI-compat endpoint exposes the reasoning content under `reasoning` — read both fields or an empty reply looks like a crash. (Same root cause as the `manage-remote-ollama` Qwen3 empty-content quirk.)
- Incumbent = Qwen3.8-27b pulled onto the same box (Ollama), same prompts, sequential (one model fully, then the other) to avoid memory pressure.

## Result (Sep 2026, both models on the M2, same battery)

- Quality: **tie on all 5** — Prism's "98.2% of FP16" claim held; tool-call JSON was clean native.
- Speed: Bonsai a flat **~20 tok/s** (1.75-bit → memory-bandwidth-light) vs Qwen3.8-27b Q4 at **12–19 tok/s** (length-dependent) — a 15–40% win, modest.
- Memory: 5.9 GB vs ~17 GB — that's the whole point of the model.
- Catches: separate fork runtime (not `ollama pull` — a different dependency in the user's stack); young + fragile on Metal (aggressive flags OOM-crashed mid-test); the 262K advertised context is theoretical on 32 GB (KV eats RAM; practical ceiling ~8–16K here).
- Verdict delivered: **hold Qwen3.8-27b as the general local brain; Bonsai = "keep on the shelf"** for footprint-driven use cases (two-model boxes, lighter always-on agent, future mobile). It's also a clean A/B since it's the same base architecture, so prompts/evals transfer.
- Teardown after the bench: `pkill llama-server` + Ollama `/api/chat keep_alive:0` to free the GPU. The test scripts live in `/tmp` (ephemeral) — this recipe is the durable artifact.
