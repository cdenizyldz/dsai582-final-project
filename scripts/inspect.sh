#!/bin/bash
# Ad-hoc inspection commands (edited as needed during development).
echo "[fp] inspect $(date +%H:%M:%S)"
grep -h "\[fp " /content/logs/current.log | tail -n 12
for f in /content/smoke/dev/*.jsonl; do [ -f "$f" ] && python scripts/peek.py "$f" | cut -c1-260; done
