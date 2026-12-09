"""Write the problems' metadata without their text, for the public repository.

    python scripts/export_items.py dev test

reads data/<split>.jsonl (made by `run_experiment.py prepare`, which downloads UGPhysics)
and writes results/<split>_items.jsonl with id, subject, level, unit and gold answer only.
The problem texts and reference solutions stay out of the repository; the ids identify
the problems in UGPhysics. scripts/demo.py replay and scripts/reeval.py need only the unit.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP = ("id", "subject", "level", "unit", "answer", "answer_type")


def main(splits):
    for split in splits:
        src = os.path.join(ROOT, "data", f"{split}.jsonl")
        dst = os.path.join(ROOT, "results", f"{split}_items.jsonl")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(src, encoding="utf-8") as f, open(dst, "w", encoding="utf-8") as g:
            n = 0
            for item in map(json.loads, f):
                g.write(json.dumps({k: item.get(k) for k in KEEP}, ensure_ascii=False) + "\n")
                n += 1
        print(f"wrote {n} items to {dst}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["dev", "test"])
