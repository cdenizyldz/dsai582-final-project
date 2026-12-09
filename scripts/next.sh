#!/bin/bash
# The job that scripts/launch.sh starts. Edit the stage list to choose what runs.
set -eu
cd "$(dirname "$0")/.."
bash scripts/stage.sh setup
LAB=lab1 METHODS=B0,P bash scripts/stage.sh lab
