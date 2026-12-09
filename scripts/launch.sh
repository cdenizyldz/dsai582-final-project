#!/bin/bash
# Start scripts/next.sh in the background (it survives a browser disconnect)
# and follow its log. If a job is already running, only follow it.
mkdir -p /content/logs
PIDFILE=/content/logs/job.pid
if [ -f "$PIDFILE" ] && kill -0 "$(cat $PIDFILE)" 2>/dev/null; then
  echo "[fp] a job is already running (pid $(cat $PIDFILE)); following its log"
else
  LOG=/content/logs/job_$(date +%m%d_%H%M%S).log
  ln -sf "$LOG" /content/logs/current.log
  setsid nohup bash scripts/next.sh > "$LOG" 2>&1 &
  echo $! > "$PIDFILE"
  echo "[fp] started job pid $(cat $PIDFILE), log $LOG"
fi
# show progress lines and errors, hide the model server's INFO chatter
tail --pid="$(cat $PIDFILE)" -n +1 -f /content/logs/current.log \
  | grep --line-buffered -v -E "INFO|WARNING|Warning|it/s\]|B/s\]|^\s*$"
echo "[fp] job ended; last lines of the full log:"
tail -n 25 /content/logs/current.log
