#!/usr/bin/env python3
"""Hermes update watcher (tag-based) — cheap monitor for the cron job.

Strategy: alert on NEW RELEASE TAGS, not commit churn. Upstream ships tags
roughly weekly; the commits between tags are CI-gated releases. We track:
  latest tag, its commit + date, how many tags beyond our current install,
and the subjects of the last tag window (bounded, stable).

Output contract (byte-stable — identical bytes => agent run suppressed):
  on-latest-tag: ...            -> we are current; silent
  no-tags: ...                  -> silent
  NEW-TAG: ... + subjects       -> a release the agent has NOT been pinged
                                    about: fire once, ping, ask for go-ahead
  awaiting-approval: ... re-ping-day=N reminded-day=M -> the newest tag was
                                    ALREADY pinged (the agent records that by
                                    running `hermes_update_watcher.py
                                    mark-alerted <tag>` right after the
                                    ping). N counts days since the original
                                    ping, M days since the last reminder
                                    (both stable, both in the bytes). The
                                    agent: N in {2,5,8} and N-M >= 3 => ONE
                                    gentle reminder, then
                                    `mark-reminded`; every other tick is
                                    [SILENT] (N>=9 means it's been left
                                    alone a week+ past the last reminder -
                                    stop nagging).
  offline: ... (streak=N)       -> persistent-outage marker, changes exactly
                                    once when the bytes change

Dedup state (this dir): hermes-alerted-tags.json (which tags were pinged)
and hermes-alerted-at.json (when the current set was first pinged).
"""
import json
import subprocess
import sys
from pathlib import Path

REPO = Path("/Users/openclaw/.hermes/hermes-agent")
STATE = Path.home() / ".hermes" / "cron" / "update-watcher-state.json"
# Tags already pinged to Asif (JSON list) + when they were first pinged.
# Keeps the bytes STABLE for a tag that is out but whose go-ahead is still
# pending: the agent fires at most once per release (the first NEW-TAG) and
# dedupes on the tag itself until we actually update.
ALERTED = Path.home() / ".hermes" / "cron" / "hermes-alerted-tags.json"
ALERTED_AT = Path.home() / ".hermes" / "cron" / "hermes-alerted-at.json"
REMINDED_AT = Path.home() / ".hermes" / "cron" / "hermes-reminded-at.json"

# /usr/bin/git on this host is a stub that exits 69 ("Xcode license not
# agreed"), which the cron env never clears. The Command Line Tools
# binary works; prefer it and fall back to PATH otherwise.
GIT = "/Library/Developer/CommandLineTools/usr/bin/git"


def _run(args, timeout=60):
    if args and args[0] == "git":
        args = [GIT] + list(args[1:])
    return subprocess.run(
        args, cwd=REPO, capture_output=True, text=True, timeout=timeout
    )


def _streak():
    fail = 0
    try:
        fail = int(STATE.read_text().strip())
    except Exception:
        pass
    return fail


def _set_streak(n):
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(str(n))
    except Exception:
        pass


def _alerted_tags():
    try:
        return set(json.loads(ALERTED.read_text()))
    except Exception:
        return set()


def _set_alerted(tags):
    try:
        ALERTED.parent.mkdir(parents=True, exist_ok=True)
        if tags:
            ALERTED.write_text(json.dumps(sorted(tags)))
        else:
            ALERTED.unlink(missing_ok=True)
    except Exception:
        pass


def _days_since_alerted():
    import time
    try:
        t0 = json.loads(ALERTED_AT.read_text())
        return int((time.time() - t0) // 86400)
    except Exception:
        return 0


def _days_since_reminded():
    import time
    try:
        t0 = json.loads(REMINDED_AT.read_text())
        return int((time.time() - t0) // 86400)
    except Exception:
        return 9999  # never reminded: a reminder is allowed (gated by N)


def _mark_reminded():
    import time
    try:
        REMINDED_AT.parent.mkdir(parents=True, exist_ok=True)
        REMINDED_AT.write_text(json.dumps(time.time()))
    except Exception:
        pass


def _mark_alerted(tags):
    """Record that the agent pinged Asif about `tags` (and reset both the
    first-ping clock and the reminder clock to now)."""
    import time
    _set_alerted(tags)
    try:
        ALERTED.parent.mkdir(parents=True, exist_ok=True)
        ALERTED_AT.write_text(json.dumps(time.time()))
        REMINDED_AT.write_text(json.dumps(time.time()))
    except Exception:
        pass


def _prune_alerted(newer):
    """Drop alert records for tags we are no longer behind on (we updated)."""
    alerted = _alerted_tags()
    if not alerted:
        return
    still = [t for t in sorted(alerted) if t in set(newer)]
    _set_alerted(still)
    if not still:
        try:
            ALERTED_AT.unlink(missing_ok=True)
        except Exception:
            pass


def main() -> str:
    try:
        f = _run(["git", "fetch", "--quiet", "origin"])
        if f.returncode != 0:
            n = _streak() + 1
            _set_streak(n)
            return f"offline: fetch failed (streak={n})"

        _set_streak(0)
        if not REMINDED_AT.exists() and ALERTED_AT.exists():
            # First run after the dedup state was introduced: the original
            # ping is also the last reminder (same content).
            try:
                REMINDED_AT.write_text(ALERTED_AT.read_text())
            except Exception:
                pass

        local = _run(["git", "rev-parse", "--short", "HEAD"]).stdout.strip()
        # hermes --version prints "Hermes Agent v0.21.3 (2026.9.14) · upstream
        # <sha-of-origin/main>" — the upstream SHA changes with EVERY commit
        # on main, which made this monitor's bytes unstable and re-fired the
        # job on every tick. Keep only "Hermes Agent v<ver> (<release>)" (the
        # base before the "·"), which changes only when we actually update.
        version = _run(["./venv/bin/hermes", "--version"]).stdout.splitlines()[0]
        version = version.split("·")[0].strip()

        # tags by creation date, newest first
        tags = _run(
            ["git", "tag", "--sort=-creatordate"]
        ).stdout.split()
        # Only stable RELEASE tags count. Upstream's release pipeline tags
        # intermediate RC/abandoned attempts on origin/main (e.g.
        # rc.7-v0.21.5, abandoned-rc.7-v0.21.5 — machine JSON tag bodies,
        # same version as the last real release) with NEWER creator dates
        # than the final release, so a raw newest-by-date pick fires a
        # bogus "NEW-TAG" for an already-installed version (seen 2026-09-25).
        import re

        def _is_release(t: str) -> bool:
            # v0.21.5 / v2026.9.24, plus 4-segment patch tags like v2026.8.16.2
            return re.match(r"^v\d+\.\d+\.\d+(\.\d+)?$", t) is not None

        tags = [t for t in tags if _is_release(t)]
        if not tags:
            return f"no-tags: {version} local={local}"

        newest = tags[0]
        newest_commit = _run(
            ["git", "rev-parse", "--short", newest]
        ).stdout.strip()
        newest_date = _run(
            ["git", "log", "-1", "--format=%cs", newest]
        ).stdout.strip()

        # our installed release: the newest *release* tag whose commit is an
        # ancestor of HEAD. Plain `git describe --tags --abbrev=0` breaks when
        # the updater stamps a non-release canary tag (v0.21.7+canary.*) right
        # on HEAD: describe returns the canary, which is filtered out of the
        # release list, so we'd look "behind" every release and nag
        # awaiting-approval for tags we already contain (seen 2026-10-12).
        merged = set(_run(["git", "tag", "--merged", "HEAD"]).stdout.split())
        mine = next((t for t in tags if t in merged), "")
        # how many tags beyond our current one
        newer = [t for t in tags if tags.index(t) < (tags.index(mine) if mine in tags else len(tags))]

        if not newer:
            _prune_alerted([])
            return (
                f"on-latest-tag: {version} local={local} "
                f"installed-tag={mine} newest-tag={newest} {newest_commit} {newest_date}"
            )

        _prune_alerted(newer)
        alerted = _alerted_tags()

        if newest in alerted:
            # Already pinged about this release and we haven't updated.
            # Both counters are stable (day-granular), so the bytes change
            # only on day boundaries; the agent policy (see cron prompt)
            # gates a single reminder at N in {2,5,8} with N-M >= 3, then
            # calls mark-reminded; everything else is [SILENT].
            days = _days_since_alerted()
            return (
                f"awaiting-approval: {version} local={local} "
                f"installed-tag={mine} newest-tag={newest} {newest_commit} {newest_date} "
                f"re-ping-day={days} reminded-day={_days_since_reminded()}"
            )

        # A release the agent has never been pinged about: full digest.
        prev = newer[-1] if len(newer) > 1 else (mine or None)
        lines = [
            f"NEW-TAG: {version} local={local} "
            f"installed-tag={mine} newest-tag={newest} {newest_commit} {newest_date} "
            f"tags-beyond-installed={','.join(newer)}"
        ]
        if prev:
            lines.extend(_subjects(prev, newest))
        return "\n".join(lines)
    except Exception as e:
        n = _streak() + 1
        _set_streak(n)
        return f"offline: {type(e).__name__} (streak={n})"


def _subjects(prev, newest):
    log = _run(["git", "log", "--format=%h %s", f"{prev}..{newest}"]).stdout
    subjects = [l for l in log.splitlines() if l.strip()]
    out = ["--- subjects since " + prev + " (capped) ---"]
    out.extend(subjects[:40])
    if len(subjects) > 40:
        out.append(f"... +{len(subjects) - 40} more")
    return out


if __name__ == "__main__":
    # Agent-side bookkeeping (call right after sending a ping/reminder):
    #   hermes_update_watcher.py mark-alerted v2026.9.21 [...]
    #   hermes_update_watcher.py mark-reminded
    if len(sys.argv) > 1 and sys.argv[1] == "mark-alerted":
        tags = _alerted_tags() | set(sys.argv[2:])
        _mark_alerted(tags)
        print(f"alerted={sorted(tags)}")
        raise SystemExit(0)
    if len(sys.argv) > 1 and sys.argv[1] == "mark-reminded":
        _mark_reminded()
        print("reminded marked")
        raise SystemExit(0)
    print(main())
