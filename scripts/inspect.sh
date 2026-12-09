#!/bin/bash
# Ad-hoc inspection commands (edited as needed during development).
echo "[fp] inspect $(date +%H:%M:%S)"
for f in /content/smoke/dev/*.jsonl; do [ -f "$f" ] && python scripts/peek.py "$f" | cut -c1-240; done
