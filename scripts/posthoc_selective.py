"""Post-hoc (not in the proposal): abstention by self-consistency vote agreement.

    python scripts/posthoc_selective.py [RESULTS_DIR]

For each threshold t, B1 answers only when at least t of its 8 samples agree (within 1 %);
prints coverage and accuracy (Wilson 95 % CI) on the test set, for comparison with the
check-gated abstention of P and its ablations (analyze.py). Uses the stored records only.
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def wilson(k, m, z=1.96):
    p = k / m
    d = 1 + z * z / m
    c = (p + z * z / (2 * m)) / d
    h = z * math.sqrt(p * (1 - p) / m + z * z / (4 * m * m)) / d
    return c - h, c + h


def main(results):
    with open(os.path.join(results, "test", "B1.jsonl"), encoding="utf-8") as f:
        recs = [json.loads(line) for line in f]
    n = len(recs)
    for t in range(1, 9):
        ans = [r for r in recs if r.get("votes") and max(r["votes"]) >= t]
        k = sum(bool(r["correct"]) for r in ans)
        lo, hi = wilson(k, len(ans)) if ans else (float("nan"), float("nan"))
        print(f"agree >= {t}/8: coverage {len(ans) / n:.3f} ({len(ans)})  "
              f"accuracy {k / max(1, len(ans)):.3f} [{lo:.3f}, {hi:.3f}]")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "results"))
