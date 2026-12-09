#!/bin/bash
# The job that scripts/launch.sh starts. Edit the stage list to choose what runs.
set -eu
cd "$(dirname "$0")/.."
bash scripts/stage.sh setup
bash scripts/stage.sh smoke
