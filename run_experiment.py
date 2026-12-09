"""Command-line entry point.

  python run_experiment.py prepare --ugphysics data/ugphysics
      -> data/dev.jsonl and data/test.jsonl (fixed seed)
  python run_experiment.py run --split dev --methods B0,B3,P
      -> results/dev/<method>.jsonl, one graded record per problem
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import time

from physcheck import data
from physcheck.grader import grade
from physcheck.methods import run_method


def cmd_prepare(args):
    if not os.path.isdir(args.ugphysics):
        print("downloading UGPhysics from Hugging Face ...")
        data.download(args.ugphysics)
    types = tuple(args.answer_types.split(","))
    pool = data.load_pool(args.ugphysics, answer_types=types)
    print(f"eligible English single-answer problems ({','.join(types)}): {len(pool)}")
    dev, test = data.split(pool, args.n_dev, args.n_test)
    data.save_split(dev, test, args.data_dir)
    print(f"saved {len(dev)} dev and {len(test)} test problems to {args.data_dir}/")


def cmd_run(args):
    from physcheck.llm import LLM
    items = data.load_split(args.split, args.data_dir)
    if args.n:
        items = items[:args.n]
    gold = {it["id"]: it for it in items}
    out_dir = os.path.join(args.results, args.split)
    os.makedirs(out_dir, exist_ok=True)
    llm = LLM(args.model, backend=args.backend)
    for name in args.methods.split(","):
        kwargs = {"k": args.k} if name == "B1" else {}
        tag = f"B1_k{args.k}" if name == "B1" else name
        path = os.path.join(out_dir, f"{tag}.jsonl")
        if os.path.exists(path) and not args.overwrite:
            print(f"skip {tag}: {path} exists (use --overwrite)")
            continue
        t0 = time.time()
        recs = run_method(name, items, llm, **kwargs)
        for r in recs:
            it = gold[r["id"]]
            r["gold"] = it["answer"]
            r["correct"] = grade(r["pred"], it["answer"], it["answer_type"])
            if "first_pred" in r:
                r["first_correct"] = grade(r["first_pred"], it["answer"], it["answer_type"])
        with open(path, "w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
        acc = sum(r["correct"] for r in recs) / len(recs)
        tok = sum(r["prompt_tokens"] + r["completion_tokens"] for r in recs) / len(recs)
        print(f"{tag:6s} acc={acc:.3f}  tokens/problem={tok:.0f}  "
              f"time={time.time() - t0:.0f}s  -> {path}")
    meta = {"model": args.model, "backend": args.backend, "split": args.split,
            "n": len(items), "python": platform.python_version(),
            "time": time.strftime("%Y-%m-%d %H:%M:%S")}
    with open(os.path.join(out_dir, "run_info.json"), "a") as f:
        f.write(json.dumps(meta) + "\n")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--ugphysics", default="data/ugphysics")
    p.add_argument("--data-dir", default="data")
    p.add_argument("--answer-types", default="NV")
    p.add_argument("--n-dev", type=int, default=64)
    p.add_argument("--n-test", type=int, default=160)
    r = sub.add_parser("run")
    r.add_argument("--split", default="dev")
    r.add_argument("--methods", default="B0,B3,P")
    r.add_argument("--n", type=int, default=0, help="use only the first n problems")
    r.add_argument("--k", type=int, default=5, help="samples for B1")
    r.add_argument("--model", default="Qwen/Qwen2.5-7B-Instruct-AWQ")
    r.add_argument("--backend", default="vllm", choices=["vllm", "hf"])
    r.add_argument("--data-dir", default="data")
    r.add_argument("--results", default="results")
    r.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()
    {"prepare": cmd_prepare, "run": cmd_run}[args.cmd](args)


if __name__ == "__main__":
    main()
