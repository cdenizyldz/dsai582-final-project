#!/bin/bash
# Ad-hoc inspection commands (edited as needed during development).
echo "[fp] inspect $(date +%H:%M:%S)"
mkdir -p /content/drive/MyDrive/dsai582_final/smoke && cp -r /content/smoke/. /content/drive/MyDrive/dsai582_final/smoke/ && cp /content/logs/current.log /content/drive/MyDrive/dsai582_final/smoke/smoke_log.txt && ls -la /content/drive/MyDrive/dsai582_final/smoke/dev
