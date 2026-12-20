"""Compare the 14B side run with the stored 7B runs on the same 64 test problems.

  python exp14b/summarize.py <14B results dir> [--out exp14b/summary_14b.md]
Reads <dir>/test/{B0,P}.jsonl and results/test/{B0,P}.jsonl (7B), keeps the subset ids,
regrades nothing (the stored 'correct' flags come from the same grader).
"""
import argparse
import json
import math
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ids = [l.strip() for l in open(os.path.join(ROOT, "exp14b", "subset_ids.txt")) if l.strip()]


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def load(path):
    if not os.path.exists(path):
        return {}
    recs = [json.loads(l) for l in open(path) if l.strip()]
    keep = set(ids)
    return {r["id"]: r for r in recs if r["id"] in keep}


def paired_boot(a, b, n_boot=10000, seed=0):
    """95% bootstrap CI of mean(a) - mean(b) over problems present in both."""
    common = sorted(set(a) & set(b))
    diffs = [int(a[i]["correct"]) - int(b[i]["correct"]) for i in common]
    if not diffs:
        return float("nan"), float("nan"), float("nan"), 0
    rng = random.Random(seed)
    boots = sorted(sum(rng.choice(diffs) for _ in diffs) / len(diffs) for _ in range(n_boot))
    return sum(diffs) / len(diffs), boots[int(.025 * n_boot)], boots[int(.975 * n_boot)], len(diffs)


def agent_stats(recs):
    pairs = [(r["trace"][k - 1].get("text"), r["trace"][k].get("text"))
             for r in recs.values() for k in range(1, len(r["trace"]))]
    revised = [r for r in recs.values() if r["calls"] > 1]
    first_passed = sum(bool(r["trace"][0].get("passed")) for r in recs.values())
    changed = sum(any(t.get("value") is not None and r["trace"][0].get("value") is not None
                      and abs(t["value"] - r["trace"][0]["value"]) > 0.01 * max(abs(r["trace"][0]["value"]), 1e-300)
                      for t in r["trace"][1:]) for r in revised)
    flagged = [r for r in recs.values() if r.get("flagged")]
    answered = [r for r in recs.values() if not r.get("flagged")]
    return {
        "n": len(recs),
        "first_passed": first_passed,
        "revised": len(revised),
        "revision_replies": len(pairs),
        "verbatim": sum(a == b for a, b in pairs),
        "repair": sum((not r["first_correct"]) and r["correct"] for r in revised),
        "harm": sum(r["first_correct"] and not r["correct"] for r in revised),
        "answer_changed": changed,
        "answered": len(answered),
        "answered_correct": sum(r["correct"] for r in answered),
        "first_correct": sum(bool(r.get("first_correct")) for r in recs.values()),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir14")
    ap.add_argument("--out", default=os.path.join(ROOT, "exp14b", "summary_14b.md"))
    a = ap.parse_args()
    runs = {("7B", m): load(os.path.join(ROOT, "results", "test", f"{m}.jsonl")) for m in ("B0", "P")}
    runs.update({("14B", m): load(os.path.join(a.dir14, "test", f"{m}.jsonl")) for m in ("B0", "P")})
    L = [f"# 14B side experiment (subset of {len(ids)} test problems)\n",
         "| model | condition | n | accuracy | 95% CI (Wilson) | tokens / problem | s / problem |",
         "|---|---|---|---|---|---|---|"]
    out = {}
    for (mod, m), recs in runs.items():
        n = len(recs)
        k = sum(r["correct"] for r in recs.values())
        lo, hi = wilson(k, n)
        tok = sum(r["prompt_tokens"] + r["completion_tokens"] for r in recs.values()) / max(n, 1)
        sec = sum(r.get("wall_seconds", 0) for r in recs.values()) / max(n, 1)
        L.append(f"| {mod} | {m} | {n} | {k / max(n, 1):.1%} | {lo:.1%}–{hi:.1%} | {tok:,.0f} | {sec:.1f} |")
        out[f"{mod}_{m}"] = {"n": n, "correct": k, "acc": k / max(n, 1), "ci": [lo, hi], "tokens": tok}
    L.append("")
    for mod in ("7B", "14B"):
        d, lo, hi, n = paired_boot(runs[(mod, "P")], runs[(mod, "B0")])
        L.append(f"{mod}: P − B0 = {d:+.1%} (paired bootstrap 95% CI {lo:+.1%} to {hi:+.1%}, n={n})")
        out[f"{mod}_P_minus_B0"] = [d, lo, hi, n]
    L += ["", "## Revisions of the agent (P)", "",
          "| model | first reply passed all checks | revised problems | revision replies | verbatim repeats | repaired | harmed | answer changed | answered (not flagged): acc |",
          "|---|---|---|---|---|---|---|---|---|"]
    for mod in ("7B", "14B"):
        s = agent_stats(runs[(mod, "P")])
        out[f"{mod}_agent"] = s
        rr = s["revision_replies"]
        L.append(f"| {mod} | {s['first_passed']}/{s['n']} | {s['revised']} | {rr} | "
                 f"{s['verbatim']} ({s['verbatim'] / rr:.1%}) | {s['repair']} | {s['harm']} | "
                 f"{s['answer_changed']} | {s['answered_correct']}/{s['answered']}"
                 + (f" ({s['answered_correct'] / s['answered']:.1%})" if s['answered'] else "") + " |"
                 if rr else f"| {mod} | {s['first_passed']}/{s['n']} | 0 | 0 | – | – | – | – | – |")
    text = "\n".join(L) + "\n"
    open(a.out, "w").write(text)
    json.dump(out, open(a.out.replace(".md", ".json"), "w"), indent=2)
    print(text)


if __name__ == "__main__":
    main()
