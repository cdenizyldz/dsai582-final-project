#!/bin/bash
# Ad-hoc inspection commands (edited as needed during development).
echo "[fp] inspect $(date +%H:%M:%S)"
du -sh ~/.cache/huggingface/hub/* 2>/dev/null | tail -5
ps -eo pid,etime,pcpu,rss,args --sort=-pcpu | grep -E "python|vllm" | grep -v grep | head -6 | cut -c1-160
echo "--- log tail (carriage returns expanded)"
tail -c 3000 /content/logs/current.log | tr '\r' '\n' | grep -v "^\s*$" | tail -8 | cut -c1-220
