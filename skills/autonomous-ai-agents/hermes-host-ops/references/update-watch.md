# Hermes update watcher (tag-based, monitor-script cron)

User policy: **no auto-updates.** Trigger = a **new release TAG** lands upstream (tags ship ~weekly, CI-gated) — one clean "upgrade ready" ping per release, not a feature digest per commit. Never pull untagged `main` into a live gateway.

## Recipe

1. **Monitor script** `~/.hermes/scripts/hermes_update_watcher.py` (copy this skill's `scripts/update_watcher.py`). Contract:
   - Output **byte-stable**, timestamp-free. States:
     - `on-latest-tag: <ver> local=<sha> installed-tag=<t> newest-tag=<t> <sha> <date>` → silent
     - `NEW-TAG: ...` → newest tag's commit + date, tags beyond installed, and the capped (40) subjects of `git log <prev-tag>..<newest-tag>`
     - `awaiting-approval: ... re-ping-day=N reminded-day=M` → the newest tag was already pinged and the update is awaiting go-ahead (dedup below)
     - `offline: <reason> (streak=N)` → persisted counter; a sustained outage changes bytes exactly once
   - `installed-tag` = newest release tag that is an ancestor of HEAD (`git tag --merged HEAD` ∩ release filter). **Pitfall (found 2026-10-12):** after an approved `hermes update` to `main`, the updater stamps a **canary tag** (`v0.21.7+canary.<ts>`) on HEAD. Old code used `git describe --tags --abbrev=0 HEAD`, which then returned the canary — not in the release list — so the watcher looked "behind" every release and nagged `awaiting-approval` for tags we already contained. The `--merged`-intersection fix makes a canary-stamped main report `on-latest-tag` (silent) as long as we contain the newest release tag. After any such script change, re-baseline the job.
   - **Pitfall (found 2026-09-23):** `hermes --version` prints `Hermes Agent v0.21.3 (2026.9.14) · upstream <sha-of-origin/main>` — the upstream SHA changes with **every** commit on main, which silently broke byte-stability and re-fired the job every tick while a release sat un-pinged. The script must strip the `· upstream ...` suffix (`version.split("·")[0]`) so the bytes change only on real state changes.
   - Use the CommandLineTools git binary (`/Library/Developer/CommandLineTools/usr/bin/git`) — `/usr/bin/git` is a license stub (exit 69) in the cron env.
  - **Pitfall (found 2026-09-25): upstream release-pipeline RC/abandoned tags.** The pipeline stamps intermediate release attempts on `origin/main` as git tags — `rc.7-v0.21.5` and `abandoned-rc.7-v0.21.5` — with **machine JSON tag bodies** (`{"attempt":7,"version":"0.21.5","autopublish":false,...}`) and **newer creator dates than the final release tag**. Their version is the *same* as the last real release, so a raw "newest tag by creator date" pick mis-fires a `NEW-TAG` for a version we already run, and the "subjects since prev tag" window then spans ~2,000 commits of untagged main. Fix: filter to **stable release tags only** before picking newest (`re.match(r"^v\d+\.\d+\.\d+(\.\d+)?$", t)`). After such a filter change the bytes flip — re-baseline the job (below) or it fires a bogus change alert on the next tick.
2. **Job**:
   ```bash
   hermes cron create --name hermes-update-watcher --deliver origin --failure-deliver origin \
     --monitor-script hermes_update_watcher.py "every 360m" '<prompt>'
   ```
   Prompt rules: single-quoted (a backtick in a double-quoted prompt gets shell-executed — that once triggered an unintended update); long prompts bind unreliably as positional args (see Long prompts). The agent: on `NEW-TAG` → one concise ping (version + date + highlight lines: new capabilities, **security fixes**, notable removals) + the standing plan (update to the tag → `hermes doctor` → restart gateways → verify platforms → report) + **ask for go-ahead**, then immediately `hermes_update_watcher.py mark-alerted <tag>`; on `awaiting-approval` → one reminder only when N ∈ {2,5,8} and N−M ≥ 3, then `mark-reminded`, else `[SILENT]`; on `on-latest-tag`/`no-tags` → `[SILENT]`; offline streak ≥3 → one notice, then silent until the bytes change again.
3. **Pre-seed the baseline** (below), then verify the job's `Changed:` line in `hermes cron list` matches your seed.

## Re-baselining (new job, or after a script change that flips the bytes)

The monitor hashes **STRIPPED** stdout. After creating the job — or after editing the script, which would otherwise fire a bogus change alert on the next tick:

1. Run the script; take `stdout.strip()`.
2. Write those bytes to `~/.hermes/cron/output/<job-id>/monitor_last_output.txt` (`<job-id>` = the short id from `hermes cron list`).
3. Set that job's `monitor_state = {"last_output_hash": sha256(stripped bytes), "last_changed_at": now}` in `~/.hermes/cron/jobs.json`. Shape note: `jobs.json` is a DICT `{"jobs": [...]}` — iterate `d["jobs"]` and match on `id`; assuming a top-level list makes the write a silent no-op (the file-write looks done, the first tick still fires). Back up `jobs.json` first; the scheduler re-reads it every tick — no restart needed. A working re-baseline script: `scripts/rebaseline_watcher.py` (runs the monitor twice to gate on stability, then writes the file + hash with backup).
4. Verify: run the script again; `sha256(stdout.strip())` must equal the stored hash.

## Dedup: one ping per release, bounded reminders

The monitor keeps state in `~/.hermes/cron/`: `hermes-alerted-tags.json` (tags already pinged), `hermes-alerted-at.json` and `hermes-reminded-at.json` (when). Mechanics:
- A tag **not** in the alerted set → `NEW-TAG` fires; the agent pings, then `hermes_update_watcher.py mark-alerted <tag>` (adds the tag, resets both clocks to now). From then on the same tag emits `awaiting-approval` with two day-granular counters — stable bytes, silent ticks.
- Reminder window: N (days since original ping) in {2,5,8} **and** N−M ≥ 3 (M = days since last reminder) → one short nudge, then `mark-reminded`. At most ~3 nudges per pending release; the last one on day 8.
- When we actually update, `_prune_alerted` drops tags we are no longer behind on; a new tag resets the cycle. If alert state is seeded mid-cycle (e.g. after a script fix), write `hermes-alerted-at.json` with the **real** original ping timestamp — the script bootstraps `hermes-reminded-at.json` from it on first run.
- In a no-context cron run the agent must never re-derive "was this already pinged?" from chat history — the state files are the single source of truth. (Reconstruction from state.db is only for recovering the original timestamp once.)

## When the user asks "should I upgrade?"

Run the SKILL.md 4-step check (where are we / what's in the gap / does it touch us / blast radius), plus:

```bash
git merge-base --is-ancestor <security-fix-sha> <installed-tag>
```

- fix **not** an ancestor → it waits for the next tag → "upgrade when the next tag lands; the watcher will fire."
- fix **is** an ancestor → we already have it → reassess the remaining gap.

## Long prompts

The CLI positional `prompt` can fail to bind when very long (job created with an empty prompt). Reliable path: create with a short placeholder, then `hermes cron edit <id> --prompt '<long single-quoted prompt>'`. Verify the final prompt with `hermes cron list` / `jobs.json`.

## After any code swap

`hermes cron list` prints a warning if running gateways serve pre-update modules (mixed `sys.modules`) — first check it is real: compare `gateway_state.json`'s `code_version`/`pid` against repo HEAD. When they match the warning is a false positive — report "already current, no restart" (restarting drops live Telegram/WhatsApp for zero benefit). Only restart when SHAs genuinely differ (drain-first; see SKILL.md). The dashboard must be relaunched (see dashboard-setup.md).
