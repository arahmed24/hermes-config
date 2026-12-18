#!/usr/bin/env python3
"""Daily check: is the auxiliary-task split (local M2 vs cloud primary) actually working?

Reads Hermes' own token-accounting table (state.db::session_model_usage), which
carries a `task` column, so every auxiliary call is attributable to a task AND a
model. That is the only place the split is observable — the Ollama bridge log
shows bare /v1/chat/completions lines with no task attribution.

Prints a short digest. Silent-on-error is deliberate: a broken probe must not
look like a routing problem.
"""
import os
import sqlite3
import sys
import time
from pathlib import Path

HOME = Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")
DB = HOME / "state.db"
CONFIG = HOME / "config.yaml"

# Tasks pinned to the local M2 in config.yaml (auxiliary.<task>).
PINNED = ["title_generation", "memory_query_rewrite", "curator", "profile_describer"]
LOCAL_MODEL = "laguna-xs-2.1:latest"
WINDOW_HOURS = 24


def window_start():
    """Earliest timestamp worth counting.

    The aux pins only exist from the moment config.yaml was last written, so a
    call recorded before that cannot be a fallback — counting it produces a
    false "M2 was down" alarm (observed: a pre-change title_generation row on
    the old model). Use the config mtime as an activation marker: it self-resets
    whenever the routing is edited.
    """
    start = time.time() - WINDOW_HOURS * 3600
    try:
        mtime = CONFIG.stat().st_mtime
        return max(start, mtime)
    except OSError:
        return start


def q(conn, sql, args=()):
    return conn.execute(sql, args).fetchall()


def main():
    if not DB.exists():
        print("aux-routing check: state.db not found — skipping")
        return 0
    try:
        conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
        conn.execute("PRAGMA query_only=ON")
    except Exception as e:
        print(f"aux-routing check: cannot open state.db ({e}) — skipping")
        return 0

    since = window_start()
    try:
        rows = q(conn, """
            SELECT COALESCE(NULLIF(task,''),'(main)') AS task,
                   model,
                   SUM(api_call_count) AS calls,
                   SUM(input_tokens + output_tokens) AS tokens,
                   MAX(last_seen) AS last
            FROM session_model_usage
            WHERE last_seen >= ?
            GROUP BY task, model
            ORDER BY calls DESC
        """, (since,))
    except Exception as e:
        print(f"aux-routing check: query failed ({e}) — skipping")
        return 0
    finally:
        conn.close()

    if not rows:
        print(f"Aux routing: no model activity in the last {WINDOW_HOURS}h.")
        return 0

    aux = [r for r in rows if r[0] != "(main)"]
    maincalls = sum(r[2] for r in rows if r[0] == "(main)")

    if not aux:
        print(f"Aux routing ({WINDOW_HOURS}h): no auxiliary calls fired — "
              f"nothing to verify yet. Main loop: {maincalls:,} calls.")
        return 0

    per_task = {}
    for task, model, calls, _tokens, _last in aux:
        per_task.setdefault(task, []).append((model, calls))

    pinned_calls = sum(c for t, m, c, _tk, _l in
                       [(r[0], r[1], r[2], r[3], r[4]) for r in aux] if t in PINNED)
    local_calls = sum(c for t, m, c, _tk, _l in
                      [(r[0], r[1], r[2], r[3], r[4]) for r in aux]
                      if t in PINNED and m == LOCAL_MODEL)
    fallback_calls = pinned_calls - local_calls

    lines = [f"Aux routing ({WINDOW_HOURS}h) — main loop {maincalls:,} calls"]
    for task in PINNED:
        entries = per_task.get(task)
        if not entries:
            lines.append(f"  {task:<20} -")
            continue
        desc = ", ".join(f"{c}× {m}" for m, c in sorted(entries, key=lambda x: -x[1]))
        lines.append(f"  {task:<20} {desc}")

    unpinned = sorted(t for t in per_task if t not in PINNED)
    if unpinned:
        lines.append(f"  (other aux: {', '.join(unpinned)})")

    if pinned_calls:
        pct = 100 * local_calls / pinned_calls
        lines.append(f"  M2 share of pinned aux calls: {local_calls}/{pinned_calls} ({pct:.0f}%)")
    if fallback_calls:
        lines.append(f"  !! {fallback_calls} pinned-aux call(s) fell back to the cloud "
                     f"(M2 asleep or bridge down)")

    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
