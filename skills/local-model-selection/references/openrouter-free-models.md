# OpenRouter Free Model Testing (2026-12-03)

## Test script

The agent-loop test in `test_agent_loop.py` validates free models by running a multi-turn conversation with tool calls. It checks:

1. **Prose** — sensible output
2. **Strict instruction** — exact output following
3. **Tool call** — correct tool selection and JSON args
4. **Math** — arithmetic correctness

## Results

| Model | Prose | Strict | Tool | Math | Verdict |
|-------|-------|--------|------|------|--------|
| `recursive/flint-v1.1:free` | 7.8s | 5.1s → 'THE QUICK BROWN' | 3.8s | 9.7s → $10.56 | **capable but dangerous** |
| `particle-ai/particle-1:free` | 6.0s | 7.2s → 'HELLO HOW ARE' | **HTTP 429** | 8.3s | **unusable** |

## The Flint trap

Flint is a reasoning model. In a test with `max_tokens: 400`:

```
usage: 163 in / 199 out
reasoning_tokens: 182  ← 91% of budget
```

With tight token budget, it returns `finish_reason: length`, empty `content`, no `tool_calls`. Always give it 2000+ tokens or set `reasoning` budget.

## Free-tier limits

- 1,000 daily requests shared across ALL free slugs
- 994 remaining (as of 2026-12-03)
- Hitting the limit causes HTTP 429 on subsequent calls

## Qwen4-35B-A3B reasoning model test (2026-12-04)

OpenRouter `qwen/qwen4-35b-a3b` is a reasoning model (provider: Alibaba). Test results:

|| max_tokens | content | reasoning_tokens |
||------------|---------|------------------|
|| 150 | `null` | 453 |
|| 200 | `null` | 150 |
|| 500 | returned | ~150 |

**Pattern:** With `max_tokens < 500`, returns `content: null` and all budget spent on hidden reasoning tokens. **Always use `max_tokens >= 500` for Qwen4-35B-A3B.**

## Deepseek-v4.1-flash:floor test (2026-12-04)

Set as primary model. Test: `2+2` → `2 + 2 = 4`. Working correctly. No reasoning token issues observed.

## General Reasoning Model Pattern

Reasoning models (Qwen4-35B-A3B, Flint, etc.) spend most `max_tokens` on hidden `reasoning_tokens`. With tight budgets:
- Returns `content: null`
- `finish_reason: length`
- No `tool_calls`

**Always use `max_tokens >= 500` for reasoning models, or explicitly set reasoning budget.**

## Recommendation

Don't use free models for production. The M2 already gives free + private + unlimited aux inference. Free models are only worth as a cloud fallback when the M2 is down AND you stay under the rate limit.
