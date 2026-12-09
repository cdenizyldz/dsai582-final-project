"""Command-line entry point.

  python run_experiment.py prepare
      download UGPhysics, write data/dev.jsonl and data/test.jsonl (fixed seed)
  python run_experiment.py run --split dev --methods B0,B3,P
      write results/dev/<method>.jsonl, one graded record per problem

Runs are resumable: problems are processed in chunks, every finished chunk is
appended to the result file, and problems already in the file are skipped.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import time
from collections import Counter

from physcheck import data
from physcheck.grader import grade
from physcheck.methods import run_method
from physcheck.units import clean_unit, parse_dimension


def log(msg: str) -> None:
    print(f"[fp {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def unit_ok(unit: str) -> bool:
    try:
        parse_dimension(unit)
        return True
    except Exception:
        return False


def cmd_prepare(args):
    if not os.path.isdir(args.ugphysics):
        log("downloading UGPhysics from Hugging Face ...")
        data.download(args.ugphysics)
    types = tuple(args.answer_types.split(","))
    levels = data.EASY_LEVELS if args.slice == "easy" else None
    pool = data.load_pool(args.ugphysics, answer_types=types, levels=levels)
    log(f"slice: {args.slice} (levels {levels or 'all'})")
    log(f"English single-answer problems of type {','.join(types)}: {len(pool)}")
    log(f"by subject: {dict(Counter(p['subject'] for p in pool))}")
    log(f"by level: {dict(Counter(p['level'] for p in pool))}")
    readable = [p for p in pool if unit_ok(p["unit"])]
    log(f"with a machine-readable unit (or none): {len(readable)}")
    log(f"most common units: {Counter(clean_unit(p['unit']) for p in pool).most_common(12)}")
    bad = Counter(p["unit"] for p in pool if not unit_ok(p["unit"])).most_common(10)
    log(f"unreadable units (dropped): {[u[:30] for u, _ in bad]}")
    dev, test = data.split(readable, args.n_dev, args.n_test)
    data.save_split(dev, test, args.data_dir)
    log(f"saved {len(dev)} dev and {len(test)} test problems to {args.data_dir}/")
    for p in dev[:3]:
        log("sample: " + json.dumps({k: str(p[k])[:150] for k in
                                     ("id", "answer", "unit", "level")}, ensure_ascii=False))


def read_records(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def mean_tokens(path: str) -> float:
    recs = read_records(path)
    return sum(r["prompt_tokens"] + r["completion_tokens"] for r in recs) / len(recs)


def choose_k(results_dir: str) -> int:
    """Samples for self-consistency so that B1 costs about as many tokens as P.

    Fixed once on the development set and stored in results/k.json.
    """
    path = os.path.join(results_dir, "k.json")
    if os.path.exists(path):
        return json.load(open(path))["k"]
    p_tok = mean_tokens(os.path.join(results_dir, "dev", "P.jsonl"))
    b0_tok = mean_tokens(os.path.join(results_dir, "dev", "B0.jsonl"))
    k = max(2, round(p_tok / b0_tok))
    json.dump({"k": k, "P_tokens_dev": p_tok, "B0_tokens_dev": b0_tok}, open(path, "w"))
    log(f"self-consistency k = {k}  (P {p_tok:.0f} tokens, B0 {b0_tok:.0f} tokens per problem)")
    return k


def cmd_run(args):
    from physcheck.llm import LLM
    items = data.load_split(args.split, args.data_dir)
    if args.n:
        items = items[:args.n]
    gold = {it["id"]: it for it in items}
    out_dir = os.path.join(args.results, args.split)
    os.makedirs(out_dir, exist_ok=True)
    llm = LLM(args.model, backend=args.backend)
    log(f"model {args.model} loaded; split {args.split}, {len(items)} problems")
    for name in args.methods.split(","):
        kwargs, tag = {}, name
        if name == "B1":
            k = choose_k(args.results) if args.k == "auto" else int(args.k)
            kwargs, tag = {"k": k}, "B1"
        if name in ("P-D", "P-L", "P-0"):  # same first prompt as P: reuse P's first reply
            firsts = {r["id"]: r["trace"][0] for r in read_records(os.path.join(out_dir, "P.jsonl"))
                      if r.get("trace") and "completion_tokens" in r["trace"][0]}
            if firsts:
                kwargs = {"first_attempts": firsts}
                log(f"{tag}: reusing P's first reply on {len(firsts)} problems")
        path = os.path.join(out_dir, f"{tag}.jsonl")
        if args.overwrite and os.path.exists(path):
            os.remove(path)
        done = {r["id"] for r in read_records(path)}
        todo = [it for it in items if it["id"] not in done]
        log(f"{tag}: {len(done)} done, {len(todo)} to do")
        for start in range(0, len(todo), args.chunk):
            chunk = todo[start:start + args.chunk]
            recs = run_method(name, chunk, llm, **kwargs)
            with open(path, "a", encoding="utf-8") as f:
                for r in recs:
                    it = gold[r["id"]]
                    r["gold"] = it["answer"]
                    r["correct"] = grade(r["pred"], it["answer"], it["answer_type"])
                    if "first_pred" in r:
                        r["first_correct"] = grade(r["first_pred"], it["answer"],
                                                   it["answer_type"])
                    f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
            log(f"{tag}: chunk of {len(chunk)} saved "
                f"({sum(r['correct'] for r in recs)} correct, "
                f"{recs[0]['wall_seconds'] * len(recs):.0f}s)")
        recs = read_records(path)
        acc = sum(r["correct"] for r in recs) / max(1, len(recs))
        tok = sum(r["prompt_tokens"] + r["completion_tokens"] for r in recs) / max(1, len(recs))
        log(f"RESULT {args.split} {tag}: n={len(recs)} acc={acc:.3f} tokens/problem={tok:.0f}")
    meta = {"model": args.model, "backend": args.backend, "split": args.split,
            "n": len(items), "methods": args.methods, "python": platform.python_version(),
            "time": time.strftime("%Y-%m-%d %H:%M:%S")}
    with open(os.path.join(out_dir, "run_info.txt"), "a") as f:
        f.write(json.dumps(meta) + "\n")
    log("run finished")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--ugphysics", default="data/ugphysics")
    p.add_argument("--data-dir", default="data")
    p.add_argument("--answer-types", default="NV")
    p.add_argument("--n-dev", type=int, default=64)
    p.add_argument("--n-test", type=int, default=256)
    p.add_argument("--slice", default="all", choices=["all", "easy"],
                   help="'easy' = pre-declared fallback if B0 < 15%% on dev")
    r = sub.add_parser("run")
    r.add_argument("--split", default="dev")
    r.add_argument("--methods", default="B0,B3,P")
    r.add_argument("--n", type=int, default=0, help="use only the first n problems")
    r.add_argument("--k", default="auto", help="samples for B1, or 'auto' (match P's tokens)")
    r.add_argument("--chunk", type=int, default=64, help="problems per saved chunk")
    r.add_argument("--model", default="Qwen/Qwen2.5-7B-Instruct-AWQ")
    r.add_argument("--backend", default="vllm", choices=["vllm", "hf"])
    r.add_argument("--data-dir", default="data")
    r.add_argument("--results", default="results")
    r.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()
    {"prepare": cmd_prepare, "run": cmd_run}[args.cmd](args)


if __name__ == "__main__":
    main()
