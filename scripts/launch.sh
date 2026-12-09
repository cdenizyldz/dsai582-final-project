#!/bin/bash
# Start scripts/next.sh in the background (it survives a browser disconnect)
# and follow its log for up to FOLLOW_MIN minutes (default 40), so the cell
# ends now and then and other cells can run. Running this again while a job
# is running only re-attaches to the log.
cd "$(dirname "$0")/.."
source scripts/env.sh
PIDFILE=/content/logs/job.pid
if [ -f "$PIDFILE" ] && kill -0 "$(cat $PIDFILE)" 2>/dev/null; then
  echo "[fp] a job is already running (pid $(cat $PIDFILE)); following its log"
else
  LOG=/content/logs/job_$(date +%m%d_%H%M%S).log
  ln -sf "$LOG" /content/logs/current.log
  setsid nohup bash scripts/next.sh > "$LOG" 2>&1 &
  JOB=$!
  echo $JOB > "$PIDFILE"
  echo "[fp] started job pid $JOB, log $LOG"
  # copy logs to Drive every 3 minutes while the job runs, and once at the end
  if [ -d /content/drive/MyDrive ]; then
    setsid nohup bash -c "while kill -0 $JOB 2>/dev/null; do cp -r /content/logs/. '$DRIVE_DIR/logs/' 2>/dev/null; sleep 180; done; cp -r /content/logs/. '$DRIVE_DIR/logs/'" >/dev/null 2>&1 &
  fi
fi
# progress lines and errors only; the model server's INFO chatter is hidden
timeout "${FOLLOW_MIN:-40}m" tail --pid="$(cat $PIDFILE)" -n +1 -f /content/logs/current.log \
  | grep --line-buffered -v -E "INFO|WARNING|Warning|it/s\]|B/s\]|^\s*$"
if kill -0 "$(cat $PIDFILE)" 2>/dev/null; then
  echo "[fp] still running; run this cell again to keep following"
else
  echo "[fp] job ended; last lines of the full log:"
  tail -n 25 /content/logs/current.log
fi
