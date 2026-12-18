#!/bin/bash
# fw_scrape_wait.sh — block until a previously-started farewatch scrape finishes,
# with 60s heartbeats (keeps the cron inactivity watchdog happy), then report.
# Usage: fw_scrape_wait.sh <logfile>   (logfile is the run's .log; done when <logfile>.done exists)
LOG="${1:?logfile required}"
if [ ! -f "$LOG" ]; then
  echo "scrape log $LOG not found — previous start failed"
  exit 1
fi
DEADLINE=$(( $(date +%s) + 1740 ))
while [ ! -f "$LOG.done" ]; do
  if [ "$(date +%s)" -ge "$DEADLINE" ]; then
    echo "SCRAPE still running after 29 min — treating as failure"
    exit 3
  fi
  echo "scrape running… $(date +%H:%M:%S) (lines: $(wc -l < "$LOG"))"
  sleep 60
done
echo "scrape finished"
echo "=== deal lines ==="
grep -a 'DEAL' "$LOG" | tail -30
echo "=== summary/no-deals ==="
grep -aE 'NO_DEALS|ERROR|failed|error' "$LOG" | tail -15
echo "=== last 20 lines ==="
tail -20 "$LOG"
