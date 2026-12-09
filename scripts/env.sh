#!/bin/bash
# Shared settings, sourced by the other scripts.
# Results go straight to Google Drive when it is mounted (so a lost Colab
# machine loses nothing), otherwise to /content/results.
DRIVE_DIR=/content/drive/MyDrive/dsai582_final
if [ -d /content/drive/MyDrive ]; then
  R=${RESULTS:-$DRIVE_DIR/results}
  mkdir -p "$R" "$DRIVE_DIR/logs"
  # bring over anything written locally before Drive was mounted (never overwrite)
  if [ -d /content/results ] && [ "$R" != /content/results ]; then cp -rn /content/results/. "$R"/ 2>/dev/null || true; fi
else
  R=${RESULTS:-/content/results}
fi
mkdir -p "$R" /content/logs
MODEL=${MODEL:-Qwen/Qwen2.5-7B-Instruct-AWQ}
BACKEND=${BACKEND:-vllm}
export R MODEL BACKEND DRIVE_DIR
