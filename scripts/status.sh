#!/bin/bash
# Short status report: is a job running, what is saved, last log lines.
PIDFILE=/content/logs/job.pid
if [ -f "$PIDFILE" ] && kill -0 "$(cat $PIDFILE)" 2>/dev/null; then echo "[fp] job RUNNING"; else echo "[fp] no job running"; fi
nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv,noheader
for f in /content/results/*/*.jsonl; do [ -f "$f" ] && echo "$(wc -l < "$f") $f"; done
cat /content/results/k.json 2>/dev/null; echo
grep -h "RESULT\|DONE\|Traceback\|Error" /content/logs/current.log 2>/dev/null | tail -n 40
echo "--- last lines"; tail -n 15 /content/logs/current.log 2>/dev/null
