#!/bin/bash
# fw_scrape.sh — run the farewatch Google Flights scrape in the BACKGROUND of this
# terminal session, then block (with progress heartbeats) until it finishes, then
# print the results. Exists because the foreground terminal timeout (60s) kills
# long calls, but backgrounded terminal children get reaped at TERMINAL_LIFETIME
# (300s) while the scrape takes ~7-15 min.
cd /Users/openclaw/.openclaw/workspace/tools/farewatch || exit 1
LOG=/tmp/fw_scrape.$(date +%s).log
rm -f "$LOG.done"
nohup ./venv/bin/python check.py -v --force >"$LOG" 2>&1 &
PID=$!
echo "farewatch scrape started (pid $PID), logging to $LOG"
DEADLINE=$(( $(date +%s) + 1800 ))
while kill -0 "$PID" 2>/dev/null; do
  if [ "$(date +%s)" -ge "$DEADLINE" ]; then
    echo "SCRAPE TIMED OUT after 1800s (pid $PID left running; check $LOG)"
    exit 3
  fi
  # heartbeat so the cron inactivity watchdog (600s) never sees a stall
  echo "scrape running… $(date +%H:%M:%S)"
  sleep 30
done
wait "$PID"
RC=$?
touch "$LOG.done"
echo "scrape finished rc=$RC"
echo "=== summary ==="
grep -aE '^(DEAL|NO_DEALS|SUMMARY|  [A-Z])' "$LOG" | tail -40
echo "=== last 30 lines ==="
tail -30 "$LOG"
exit "$RC"
