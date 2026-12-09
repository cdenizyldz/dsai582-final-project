#!/bin/bash
# The job that scripts/launch.sh starts. It works through scripts/queue.txt:
# one shell command per line, in order. A finished line is remembered in
# /content/logs/queue_done.txt and never run again. The queue is re-read (git
# pull) after every command, so work can be added while the job runs; with an
# empty queue the job waits up to 2 hours for new lines, then ends.
set -u
cd "$(dirname "$0")/.."
DONE=/content/logs/queue_done.txt
touch "$DONE"
idle=0
while true; do
  git pull -q 2>/dev/null || true
  line=$(grep -v -E '^\s*(#|$)' scripts/queue.txt | grep -F -x -v -f "$DONE" | head -n 1)
  if [ -z "$line" ]; then
    [ "$idle" -ge 120 ] && break
    sleep 60; idle=$((idle + 1)); continue
  fi
  idle=0
  echo "[fp] queue: start  $line"
  if bash -c "$line"; then echo "[fp] queue: done   $line"; else echo "[fp] queue: FAILED $line"; fi
  echo "$line" >> "$DONE"
done
echo "[fp] queue empty for 2 hours; job ends"
