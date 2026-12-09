#!/bin/bash
# Short status report: is a job running, what is saved, last log lines.
cd "$(dirname "$0")/.."
source scripts/env.sh
PIDFILE=/content/logs/job.pid
if [ -f "$PIDFILE" ] && kill -0 "$(cat $PIDFILE)" 2>/dev/null; then echo "[fp] job RUNNING"; else echo "[fp] no job running"; fi
echo "[fp] results dir: $R"
nvidia-smi --query-gpu=name,memory.used,memory.total,utilization.gpu --format=csv,noheader
for f in "$R"/*/*.jsonl /content/smoke/*/*.jsonl; do [ -f "$f" ] && echo "$(wc -l < "$f") $f"; done
cat "$R/k.json" 2>/dev/null; echo
grep -h "RESULT\|DONE\|Traceback\|Error\|chunk" /content/logs/current.log 2>/dev/null | tail -n 30
echo "--- queue (done)"; cat /content/logs/queue_done.txt 2>/dev/null
echo "--- last lines"; tail -n 12 /content/logs/current.log 2>/dev/null
