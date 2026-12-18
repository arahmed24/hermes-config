# Model cost / routing audit

Answering "where is my inference spend going, and should I move it?" — a data pull against
Hermes' own accounting, not a memory exercise.

## The ledger

`~/.hermes/state.db`, table `session_model_usage`. Open read-only so a busy gateway can't
block you:

```bash
sqlite3 "file:$HOME/.hermes/state.db?mode=ro" \
  "PRAGMA query_only=ON; SELECT 1;"
```

Columns (read `PRAGMA table_info(session_model_usage)` before writing any query):

- `task` — the aux slot that fired. **The main loop is the empty string `''`, not NULL.**
  `WHERE task IS NULL` matches nothing and returns a silently empty result set.
- `billing_provider` — `custom`, `custom:<name>:<port>`, `openrouter`, …
- `model`, `api_call_count`, `input_tokens`, `output_tokens`, `estimated_cost_usd`
- `first_seen`, `last_seen` — unix seconds; window with `last_seen > strftime('%s','now') - N*86400`

Group by `task, billing_provider, model` and `SUM` the counters. That single query answers
which role hit which backend, at what volume, for what it cost.

## Three traps that produce wrong answers

**1. `task IS NULL` finds nothing.** Use `task=''`. The distinct values are `''`, `compression`,
`vision`, `cache_warm`, `title_generation`, `approval`, `background_review` (plus whatever else
is configured). A zero-row result from a NULL filter looks like "no cloud usage" — it is a
broken query.

**2. Routing variants record $0.00.** `agent/usage_pricing.py` has no row for a `:floor` (or
other variant) suffix, so those rows land at `estimated_cost_usd = 0.0000` while still carrying
full token counts. **A $0.00 row with non-zero tokens is a pricing-lookup miss, not free
traffic.** Price it at the base model's rate and report both figures — recorded and corrected.
Quoting the recorded total understates the bill by several times and makes a real optimization
look like a rounding error.

**3. Log counts and DB counts disagree, and both are right.** `grep "API call #" ~/.hermes/logs/agent.log*`
counts calls over the whole rotated window; the DB counts over the window you pick. The log has no
task attribution; the DB does. Name the window with every figure. If an earlier answer in the same
conversation used the other source, correct it explicitly rather than swapping numbers silently.

## Log-side counts (no task attribution)

```bash
cat ~/.hermes/logs/agent.log* | grep -h "API call #" \
  | grep -oE "model=\S+ provider=\S+" | awk '{print $2}' | sort | uniq -c | sort -rn
```

`model=` values contain no commas, so whitespace splitting works. `usage=unavailable` on a line
does NOT mean the tokens are unknowable — they are in `state.db`; it means that line's own usage
field is empty. Do not conclude "can't split local vs cloud" from a log line.

## Attributing the spend

Split the grouped rows into three buckets and report all three:

- **Housekeeping** — the named aux tasks. Usually a small share of a small bill.
- **Main-model fallback** — `task=''` on a cloud provider. Typically the majority, and the one the
  user is not asking about.
- **Local** — `billing_provider LIKE 'custom%'`. Compare token volume, not call count: a local box
  handles the long prompts, so its *token* share runs far above its *call* share. Quoting call share
  alone makes local look weaker than it is.

Then convert to a daily and monthly figure. If the total is under a few dollars a month, say so —
that reframes the whole question and is usually the most useful sentence in the answer.

## Reading the fallback volume

A large `task=''` cloud count with a small average `input_tokens` per call is the signature of a
**starved primary box**, not of misconfigured aux routing: short turns are being rerouted because the
local endpoint returns empty or times out. Confirm on the box itself — high pageout counts, low free-
memory percentage, and a model whose weights exceed the RAM pool (mmap-from-SSD) together mean the
primary is the bottleneck. Fixing its memory pressure removes the cloud spend; relocating aux tasks
does not.

## Before recommending new hardware

Probe the candidate box for headroom, not for software presence. "The runtime is installed" is not
readiness. On the box: `df -h` (free disk), `vm_stat` (free vs inactive), swap in use, whether the
server is listening (`/api/version`, `/api/ps`), and top RSS processes. A box with the runtime
installed, zero models pulled, and single-digit-percent free RAM would evict whatever already runs
there.

Compute payback: monthly spend ÷ candidate price. If it is years, say so and redirect to the free
fixes — repair the dead local endpoint, relieve the starved primary, raise
`compression.threshold` / enable proactive prune to cut compression *volume* without changing its
provider. Only recommend a purchase once those are exhausted.

## Verifying a routing change

`auxiliary.<task>.provider: custom:<name>` is honoured — the named-custom arm deliberately keeps the
full `custom:<name>` string so the entry's `api_mode` and `base_url` apply; collapsing it to bare
`custom` strips the mode and 404s. Add a `fallback_chain` so an offline local box degrades to cloud
instead of hard-failing. Then make one live call to the pinned route and re-query the ledger to
confirm the rows actually moved — a config write is not a routing change.
