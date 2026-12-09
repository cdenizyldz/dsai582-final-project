"""Analysis for the paper.

  python analyze.py --split test
writes results/<split>/summary.md and acc_vs_tokens.png:
  * accuracy with 95 % bootstrap intervals, tokens, calls, time   (RQ1)
  * P vs each baseline: McNemar exact test, paired-bootstrap CI, Holm (RQ1)
  * each check as an error detector: firing rate, precision, recall (RQ2)
  * repair / harm of revision and the accuracy-coverage trade-off   (RQ3)
  python analyze.py --split test --export-errors
writes results/<split>/errors_to_label.csv (wrong B0 answers, for the taxonomy).
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
from math import comb

import numpy as np

RNG = np.random.default_rng(2026705036)
BASELINE_ORDER = ["B0", "B1", "B2", "B3", "B4"]


def load(split_dir):
    runs = {}
    for path in sorted(glob.glob(os.path.join(split_dir, "*.jsonl"))):
        name = os.path.basename(path)[:-6]
        with open(path, encoding="utf-8") as f:
            recs = [json.loads(line) for line in f]
        runs[name] = {r["id"]: r for r in recs}
    return runs


def boot_ci(x, n_boot=5000):
    x = np.asarray(x, float)
    idx = RNG.integers(0, len(x), (n_boot, len(x)))
    m = x[idx].mean(1)
    return np.percentile(m, 2.5), np.percentile(m, 97.5)


def mcnemar_exact(a, b):
    """Two-sided exact McNemar test on paired 0/1 vectors."""
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    n01, n10 = int((~a & b).sum()), int((a & ~b).sum())
    n = n01 + n10
    if n == 0:
        return 1.0, n01, n10
    k = min(n01, n10)
    p = sum(comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p), n01, n10


def holm(pvals):
    order = np.argsort(pvals)
    adj, running = np.empty(len(pvals)), 0.0
    for rank, i in enumerate(order):
        running = max(running, (len(pvals) - rank) * pvals[i])
        adj[i] = min(1.0, running)
    return adj


def detector_stats(fired, wrong):
    fired, wrong = np.asarray(fired, bool), np.asarray(wrong, bool)
    tp = int((fired & wrong).sum())
    prec = tp / fired.sum() if fired.sum() else float("nan")
    rec = tp / wrong.sum() if wrong.sum() else float("nan")
    return {"fire_rate": fired.mean(), "precision": prec, "recall": rec,
            "fired": int(fired.sum()), "wrong": int(wrong.sum())}


def fmt(x, d=3):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"


def analyze(split_dir):
    runs = load(split_dir)
    ids = sorted(set.intersection(*[set(r) for r in runs.values()]))
    lines = [f"# Results ({os.path.basename(split_dir)}, {len(ids)} problems)\n"]

    # ---- RQ1: accuracy and compute
    lines += ["## Accuracy and compute\n",
              "| condition | accuracy | 95% CI | tokens/problem | calls/problem | s/problem |",
              "|---|---|---|---|---|---|"]
    summary = {}
    for name, recs in runs.items():
        acc = [recs[i]["correct"] for i in ids]
        tok = np.mean([recs[i]["prompt_tokens"] + recs[i]["completion_tokens"] for i in ids])
        gen = np.mean([recs[i]["completion_tokens"] for i in ids])
        calls = np.mean([recs[i]["calls"] for i in ids])
        sec = np.mean([recs[i].get("wall_seconds", 0) for i in ids])
        lo, hi = boot_ci(acc)
        summary[name] = {"acc": float(np.mean(acc)), "tokens": float(tok),
                         "gen_tokens": float(gen), "calls": float(calls)}
        lines.append(f"| {name} | {np.mean(acc):.3f} | [{lo:.3f}, {hi:.3f}] | {tok:.0f} "
                     f"(gen {gen:.0f}) | {calls:.2f} | {sec:.1f} |")

    # ---- RQ1: paired tests P vs baselines
    if "P" in runs:
        p_vec = np.array([runs["P"][i]["correct"] for i in ids])
        names = [n for n in runs if n in BASELINE_ORDER]
        rows, pvals = [], []
        for n in names:
            b_vec = np.array([runs[n][i]["correct"] for i in ids])
            p, n01, n10 = mcnemar_exact(b_vec, p_vec)
            diff = p_vec.astype(float) - b_vec
            lo, hi = boot_ci(diff)
            rows.append((n, diff.mean(), lo, hi, n01, n10, p))
            pvals.append(p)
        adj = holm(np.array(pvals)) if pvals else []
        lines += ["\n## P versus each baseline (paired by problem)\n",
                  "| baseline | P - baseline | 95% CI | only P right | only baseline right | p (McNemar) | p (Holm) |",
                  "|---|---|---|---|---|---|---|"]
        for (n, d, lo, hi, n01, n10, p), pa in zip(rows, adj):
            lines.append(f"| {n} | {d:+.3f} | [{lo:+.3f}, {hi:+.3f}] | {n01} | {n10} | {p:.3f} | {pa:.3f} |")

    # ---- RQ2 / RQ3 for every agent variant
    for name in [n for n in runs if n.startswith("P")]:
        recs = [runs[name][i] for i in ids]
        first = [r["trace"][0] for r in recs]
        wrong = [not r.get("first_correct", False) for r in recs]
        dim_fired = [not (t.get("dim") or {}).get("passed", False) for t in first]
        lim_fired = [not (t.get("lim") or {}).get("passed", False) for t in first]
        exec_err = [bool(t.get("errors")) for t in first]
        lines += [f"\n## {name}: checks as error detectors (first attempt)\n",
                  f"First-attempt accuracy: {1 - np.mean(wrong):.3f}; execution problems on "
                  f"{np.mean(exec_err):.3f} of problems.\n",
                  "| detector | fires on | precision | recall |", "|---|---|---|---|"]
        for label, fired in [("dimension check", dim_fired), ("limit check", lim_fired),
                             ("either check", np.logical_or(dim_fired, lim_fired)),
                             ("execution error", exec_err)]:
            s = detector_stats(fired, wrong)
            lines.append(f"| {label} | {s['fire_rate']:.3f} ({s['fired']}) | "
                         f"{fmt(s['precision'])} | {fmt(s['recall'])} |")
        revised = [r for r in recs if r["calls"] > 1]
        repair = sum((not r["first_correct"]) and r["correct"] for r in revised)
        harm = sum(r["first_correct"] and not r["correct"] for r in revised)
        lines.append(f"\nRevised {len(revised)} problems: repaired (wrong->right) {repair}, "
                     f"harmed (right->wrong) {harm}.")
        flagged = np.array([bool(r.get("flagged")) for r in recs])
        correct = np.array([r["correct"] for r in recs])
        cov = 1 - flagged.mean()
        sel = correct[~flagged].mean() if (~flagged).any() else float("nan")
        lines.append(f"Abstaining on flagged answers: coverage {cov:.3f}, accuracy on answered "
                     f"{fmt(sel)} (vs {correct.mean():.3f} answering all).")

    with open(os.path.join(split_dir, "summary.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(split_dir, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    plot(summary, os.path.join(split_dir, "acc_vs_tokens.png"))
    print("\n".join(lines))


def plot(summary, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(4.5, 3.2))
    for name, s in summary.items():
        is_agent = name.startswith("P")
        ax.scatter(s["tokens"], s["acc"], s=40, color="#c0392b" if is_agent else "#2c3e50")
        ax.annotate(name, (s["tokens"], s["acc"]), textcoords="offset points", xytext=(4, 4),
                    fontsize=8)
    ax.set_xlabel("tokens per problem (prompt + generated)")
    ax.set_ylabel("accuracy")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=200)


def export_errors(split_dir, n_max=120):
    runs = load(split_dir)
    b0, p = runs.get("B0"), runs.get("P")
    rows = []
    for i, r in b0.items():
        if r["correct"]:
            continue
        pr = p.get(i) if p else None
        t = pr["trace"][0] if pr else {}
        rows.append({
            "id": i, "subject": r["subject"], "gold": r["gold"], "b0_answer": r["pred"],
            "b0_solution": r["trace"][0][-2500:],
            "P_dim_fired": None if not pr else not (t.get("dim") or {}).get("passed", False),
            "P_lim_fired": None if not pr else not (t.get("lim") or {}).get("passed", False),
            "P_correct": None if not pr else pr["correct"],
            "error_type": "", "notes": ""})
    RNG.shuffle(rows)
    path = os.path.join(split_dir, "errors_to_label.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows[:n_max])
    print(f"wrote {min(n_max, len(rows))} rows to {path}")


def export_audit(split_dir, n=100):
    """Random grader decisions (all conditions) for a hand check of the grader."""
    runs = load(split_dir)
    rows = []
    for name, recs in runs.items():
        for r in recs.values():
            last = r["trace"][-1] if r["trace"] else ""
            text = last if isinstance(last, str) else (last.get("text") or "")
            rows.append({"condition": name, "id": r["id"], "gold": r["gold"],
                         "prediction": r["pred"], "grader_says_correct": r["correct"],
                         "end_of_output": text[-400:], "human_says_correct": ""})
    RNG.shuffle(rows)
    path = os.path.join(split_dir, "grader_audit.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows[:n])
    print(f"wrote {min(n, len(rows))} rows to {path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--results", default="results")
    ap.add_argument("--export-errors", action="store_true")
    ap.add_argument("--export-audit", action="store_true")
    args = ap.parse_args()
    d = os.path.join(args.results, args.split)
    if args.export_errors:
        export_errors(d)
    elif args.export_audit:
        export_audit(d)
    else:
        analyze(d)
