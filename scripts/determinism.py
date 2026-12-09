"""How reproducible is greedy decoding on the GPU? Compare two runs of one condition.

    python scripts/determinism.py RUN_A.jsonl RUN_B.jsonl [OUT.json]

For example the dev B0 run in results/dev/B0.jsonl and the B0 run of the development
lab (lab1/dev/B0.jsonl), which used the same prompt, model and settings. vLLM batches
requests and its GPU kernels do not add floating-point numbers in a fixed order, so
greedy decoding can still pick a different token when two candidates are almost tied;
after that the two outputs go separate ways. Prints how many problems got the identical
text, the same final number, and the same grade.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from physcheck.grader import grade, numbers_match, parse_number  # noqa: E402


def first_text(rec):
    t = rec["trace"][0]
    return t if isinstance(t, str) else t.get("text")


def same_number(a, b):
    va, vb = parse_number(a), parse_number(b)
    return (va is None and vb is None) or numbers_match(va, vb)


def main(path_a, path_b):
    a = {r["id"]: r for r in map(json.loads, open(path_a, encoding="utf-8"))}
    b = {r["id"]: r for r in map(json.loads, open(path_b, encoding="utf-8"))}
    ids = sorted(set(a) & set(b))
    same_text = sum(first_text(a[i]) == first_text(b[i]) for i in ids)
    same_pred = sum(same_number(a[i]["pred"], b[i]["pred"]) for i in ids)
    grade_a = {i: grade(a[i]["pred"], a[i]["gold"], "NV") for i in ids}
    grade_b = {i: grade(b[i]["pred"], b[i]["gold"], "NV") for i in ids}
    same_grade = sum(grade_a[i] == grade_b[i] for i in ids)
    print(f"{len(ids)} problems in both runs")
    print(f"  identical first output: {same_text}")
    print(f"  same final number:      {same_pred}")
    print(f"  same grade:             {same_grade}")
    print(f"  accuracy: {sum(grade_a.values()) / len(ids):.3f} vs {sum(grade_b.values()) / len(ids):.3f}")
    return {"n": len(ids), "same_text": same_text, "same_pred": same_pred,
            "same_grade": same_grade}


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    res = main(sys.argv[1], sys.argv[2])
    if len(sys.argv) == 4:  # e.g. results/determinism.json, read by scripts/fill_paper.py
        with open(sys.argv[3], "w") as f:
            json.dump(res, f, indent=2)
