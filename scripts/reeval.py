"""Run the tools again on the stored first replies of an agent condition (no model calls).

    python scripts/reeval.py --results results --split test --method P

The harness used for the reported runs passes the model's ```python block to Python
unchanged. When the model nests that block under a numbered list item ("3. FORMULA:"),
every line is indented and Python stops with an IndentationError before the checks can
run. This script evaluates each stored first reply twice: as the frozen harness did, and
with the common indentation removed (textwrap.dedent). It prints how many first attempts
the checks could judge and the detector statistics in both cases, and writes them to
RESULTS/SPLIT/reeval_METHOD.json, so the effect of that bug on the reported numbers is
visible. The boxed answer, and so the first-attempt accuracy, does not depend on it.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import textwrap
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import numpy as np  # noqa: E402

import physcheck.methods as M  # noqa: E402
from analyze import detection, failure_kind, first_attempt_signals, load  # noqa: E402

CHECKS = {"P": (True, True), "P-D": (True, False), "P-L": (False, True), "P-0": (False, False)}
FROZEN_CODE_BLOCK = M.code_block


def dedented_code_block(text, lang, must_match=None):
    block = FROZEN_CODE_BLOCK(text, lang, must_match)
    return None if block is None else textwrap.dedent(block)


def load_items(results, split):
    for path in (os.path.join(ROOT, "data", f"{split}.jsonl"),
                 os.path.join(results, f"{split}.jsonl"),
                 os.path.join(results, f"{split}_items.jsonl")):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return {it["id"]: it for it in map(json.loads, f)}
    sys.exit(f"no items for split {split}: need data/{split}.jsonl or {results}/{split}.jsonl")


def evaluate_all(texts, items, flags, dedent, workers=8):
    M.code_block = dedented_code_block if dedent else FROZEN_CODE_BLOCK
    try:
        with ThreadPoolExecutor(workers) as pool:
            return list(pool.map(lambda a: M.evaluate_attempt(a[0], a[1], *flags),
                                 zip(texts, items)))
    finally:
        M.code_block = FROZEN_CODE_BLOCK


def summarize(first, wrong):
    sig = first_attempt_signals(first)
    det, base = detection(sig, wrong)
    kinds = {}
    for k in filter(None, map(failure_kind, first)):
        kinds[k] = kinds.get(k, 0) + 1
    return {"usable": int(sig["usable"].sum()), "n": len(first), "base_error_rate": base,
            "detectors": det, "unusable": dict(sorted(kinds.items(), key=lambda kv: -kv[1]))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(ROOT, "results"))
    ap.add_argument("--split", default="test")
    ap.add_argument("--method", default="P", choices=sorted(CHECKS))
    args = ap.parse_args()
    runs = load(os.path.join(args.results, args.split))
    recs = sorted(runs[args.method].values(), key=lambda r: r["id"])
    items = load_items(args.results, args.split)
    texts = [r["trace"][0]["text"] for r in recs]
    its = [items[r["id"]] for r in recs]
    wrong = np.array([not r.get("first_correct", False) for r in recs])
    flags = CHECKS[args.method]
    out = {"method": args.method, "split": args.split,
           "stored": summarize([r["trace"][0] for r in recs], wrong),
           "frozen": summarize(evaluate_all(texts, its, flags, dedent=False), wrong)}
    fixed = evaluate_all(texts, its, flags, dedent=True)
    out["dedent"] = summarize(fixed, wrong)
    # first attempts that would also have passed the enabled checks with the fix
    out["dedent"]["passed"] = int(sum(a["passed"] for a in fixed))
    out["frozen_passed"] = int(sum(r["trace"][0].get("passed", False) for r in recs))
    path = os.path.join(args.results, args.split, f"reeval_{args.method}.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=2, default=float)
    print(f"{args.method} on {args.split}: {len(recs)} first replies")
    for key, title in [("stored", "as stored"), ("frozen", "frozen harness, run again"),
                       ("dedent", "with the indentation fix")]:
        s = out[key]
        print(f"\n{title}: checks could judge {s['usable']} of {s['n']}; "
              f"base error rate {s['base_error_rate']:.3f}")
        print("  not judged: " + (", ".join(f"{k} {v}" for k, v in s["unusable"].items()) or "-"))
        for label, d in s["detectors"].items():
            print(f"  {label:17s} fires {d['fire_rate']:.3f} ({int(d['fired'])})  "
                  f"precision {d['precision']:.3f}  recall {d['recall']:.3f}  lift {d['lift']:.2f}")
    print(f"\nfirst attempts passing the enabled checks: frozen {out['frozen_passed']}, "
          f"with the fix {out['dedent']['passed']}")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
