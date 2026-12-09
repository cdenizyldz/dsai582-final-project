#!/bin/bash
# The job that scripts/launch.sh starts. Edit the stage list to choose what runs.
set -eu
cd "$(dirname "$0")/.."
rm -f data/dev.jsonl data/test.jsonl   # one-off: re-split with the stricter data filter
bash scripts/stage.sh setup
bash scripts/stage.sh smoke
