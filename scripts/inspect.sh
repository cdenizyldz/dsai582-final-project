#!/bin/bash
# Ad-hoc inspection commands (edited as needed during development).
echo "[fp] inspect $(date +%H:%M:%S)  cpus: $(nproc)  load: $(cut -d' ' -f1-3 /proc/loadavg)"
ps -eo pcpu,etimes,args --sort=-pcpu | head -n 6 | cut -c1-110
