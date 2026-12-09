#!/bin/bash
# One stage of the experiment. Usage: bash scripts/stage.sh <setup|smoke|dev|test|lab>
# Every stage can be run again: finished work is skipped.
set -eu
cd "$(dirname "$0")/.."
git pull -q 2>/dev/null || true   # pick up fixes pushed while a job runs
source scripts/env.sh
echo "[fp] stage $1, results in $R, model $MODEL ($BACKEND)"

case "$1" in
  setup)
    nvidia-smi --query-gpu=name,memory.total --format=csv
    python -c "import vllm" 2>/dev/null || pip install -q vllm
    pip install -q pint sympy huggingface_hub
    pip freeze | grep -i -E "^(vllm|torch|transformers|sympy|pint)==" | tee "$R/versions.txt"
    python -m pytest -q
    [ -f data/test.jsonl ] || python run_experiment.py prepare --slice "${SLICE:-all}"
    cp data/dev.jsonl data/test.jsonl "$R/"
    ;;
  smoke)
    python run_experiment.py run --split dev --n 12 --methods B0,B3,P \
        --results /content/smoke --overwrite --model "$MODEL" --backend "$BACKEND"
    ;;
  dev)
    python run_experiment.py run --split dev --methods P,B0,B2,B3,B4,P-D,P-L,P-0,B1 \
        --results "$R" --model "$MODEL" --backend "$BACKEND"
    python analyze.py --split dev --results "$R"
    python analyze.py --split dev --results "$R" --export-audit
    ;;
  test)
    python scripts/check_rule.py "$R/dev/B0.jsonl"   # pre-declared: B0 dev accuracy >= 15%
    python run_experiment.py run --split test --methods B0,P,B3,B2,B4,B1,P-D,P-L,P-0 \
        --results "$R" --model "$MODEL" --backend "$BACKEND"
    python analyze.py --split test --results "$R"
    python analyze.py --split test --results "$R" --export-errors
    ;;
  lab)  # development runs on dev, kept apart from the reported results
    python run_experiment.py run --split dev --methods "${METHODS:-B0,P}" ${N:+--n $N} \
        --results "$DRIVE_DIR/lab/${LAB:-lab}" --overwrite --model "$MODEL" --backend "$BACKEND"
    ;;
  *) echo "unknown stage $1"; exit 1 ;;
esac
echo "[fp] STAGE $1 DONE"
