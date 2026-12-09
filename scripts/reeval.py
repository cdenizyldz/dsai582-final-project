"""Run the tools again on the stored first replies of an agent condition (no model calls).

    python scripts/reeval.py --results results --split test --method P

Two harness bugs were found after the test run (README, "Known issues"):
  * the model's ```python block went to Python unchanged; when the model nested it under a
    numbered list item ("3. FORMULA:"), every line was indented and Python stopped with an
    IndentationError before the checks could run;
  * some LaTeX units were misread, e.g. \\mathrm{m/s}^{2} as (m/s)^2, \\mu\\mathrm{C} as
    atomic mass unit times coulomb, J/kg°C not at all.
The fixes are in the code but off by default (PHYSCHECK_FIXES=1 turns them on), so the
stored results are reproduced exactly. This script evaluates each stored first reply with
the frozen harness and with the fixes, and prints how many first attempts the checks could
judge and the detector statistics in both cases. It writes them to
RESULTS/SPLIT/reeval_METHOD.json. The boxed answer, and so the first-attempt accuracy,
does not depend on the harness.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import numpy as np  # noqa: E402

import physcheck.methods as M  # noqa: E402
from analyze import detection, failure_kind, first_attempt_signals, load  # noqa: E402

CHECKS = {"P": (True, True), "P-D": (True, False), "P-L": (False, True), "P-0": (False, False)}


def load_items(results, split):
    for path in (os.path.join(ROOT, "data", f"{split}.jsonl"),
                 os.path.join(results, f"{split}.jsonl"),
                 os.path.join(results, f"{split}_items.jsonl")):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return {it["id"]: it for it in map(json.loads, f)}
    sys.exit(f"no items for split {split}: need data/{split}.jsonl or {results}/{split}.jsonl")


def evaluate_all(texts, items, flags, fixed, workers=8):
    """evaluate_attempt on every reply; the checks' subprocesses inherit the switch."""
    old = os.environ.pop("PHYSCHECK_FIXES", None)
    if fixed:
        os.environ["PHYSCHECK_FIXES"] = "1"
    try:
        with ThreadPoolExecutor(workers) as pool:
            return list(pool.map(lambda a: M.evaluate_attempt(a[0], a[1], *flags),
                                 zip(texts, items)))
    finally:
        os.environ.pop("PHYSCHECK_FIXES", None)
        if old is not None:
            os.environ["PHYSCHECK_FIXES"] = old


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
           "frozen": summarize(evaluate_all(texts, its, flags, fixed=False), wrong)}
    fixed = evaluate_all(texts, its, flags, fixed=True)
    out["fixed"] = summarize(fixed, wrong)
    # first attempts that pass the enabled checks (and agree with the boxed answer)
    out["fixed"]["passed"] = int(sum(a["passed"] for a in fixed))
    out["frozen_passed"] = int(sum(r["trace"][0].get("passed", False) for r in recs))
    out["changed_status"] = int(sum(a["passed"] != r["trace"][0].get("passed", False)
                                    for a, r in zip(fixed, recs)))
    path = os.path.join(args.results, args.split, f"reeval_{args.method}.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=2, default=float)
    print(f"{args.method} on {args.split}: {len(recs)} first replies")
    for key, title in [("stored", "as stored"), ("frozen", "frozen harness, run again"),
                       ("fixed", "with the fixes (PHYSCHECK_FIXES=1)")]:
        s = out[key]
        print(f"\n{title}: checks could judge {s['usable']} of {s['n']}; "
              f"base error rate {s['base_error_rate']:.3f}")
        print("  not judged: " + (", ".join(f"{k} {v}" for k, v in s["unusable"].items()) or "-"))
        for label, d in s["detectors"].items():
            print(f"  {label:17s} fires {d['fire_rate']:.3f} ({int(d['fired'])})  "
                  f"precision {d['precision']:.3f}  recall {d['recall']:.3f}  lift {d['lift']:.2f}")
    print(f"\nfirst attempts passing the enabled checks: frozen {out['frozen_passed']}, "
          f"with the fixes {out['fixed']['passed']} ({out['changed_status']} changed)")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
