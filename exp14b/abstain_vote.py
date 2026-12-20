"""GPU-free comparison (exploratory, added 20 Dec): when should the system answer?

Checks rule (paper): P answers only when every check passed (not flagged).
Vote rule: B1 (k = 8 samples) answers only when at least m of the 8 samples agree
(numbers within 1 %, the clusters B1 already stored in 'votes'); m = 5 stated in
advance, the other m shown as a curve. Uses only the stored records in results/.
  python exp14b/abstain_vote.py [--split test]
"""
import argparse
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def load(split, m):
    return {r["id"]: r for r in map(json.loads, open(os.path.join(ROOT, "results", split, f"{m}.jsonl")))}


def row(name, recs, mask):
    ans = [r for r in recs if mask(r)]
    k, n = sum(r["correct"] for r in ans), len(ans)
    lo, hi = wilson(k, n)
    return (f"| {name} | {n}/{len(recs)} ({n / len(recs):.1%}) | {k}/{n} = "
            f"{k / n:.1%} | {lo:.1%}–{hi:.1%} | {k / len(recs):.1%} |" if n else
            f"| {name} | 0/{len(recs)} | – | – | 0 |"), {"answered": n, "correct": k, "n": len(recs)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test")
    a = ap.parse_args()
    b1, p = load(a.split, "B1"), load(a.split, "P")
    ids = sorted(set(b1) & set(p))
    b1l, pl = [b1[i] for i in ids], [p[i] for i in ids]
    top = lambda r: max(r.get("votes") or [0])
    L = [f"# When to answer: checks vs. a vote ({a.split}, {len(ids)} problems)\n",
         "| rule | answered (coverage) | accuracy on answered | 95% CI | correct answers / all problems |",
         "|---|---|---|---|---|"]
    out = {}
    s, out["P_checks_pass"] = row("P: every check passed", pl, lambda r: not r.get("flagged"))
    L.append(s)
    s, out["B1_vote_ge5"] = row("B1: ≥5 of 8 samples agree", b1l, lambda r: top(r) >= 5)
    L.append(s)
    L.append("")
    L.append("Vote threshold curve (B1):\n")
    L += ["| m (samples that agree) | answered | accuracy on answered | 95% CI |", "|---|---|---|---|"]
    for m in range(1, 9):
        ans = [r for r in b1l if top(r) >= m]
        k, n = sum(r["correct"] for r in ans), len(ans)
        lo, hi = wilson(k, n)
        L.append(f"| ≥{m} | {n} ({n / len(ids):.1%}) | {k / n:.1%} | {lo:.1%}–{hi:.1%} |" if n else f"| ≥{m} | 0 | – | – |")
        out[f"B1_vote_ge{m}"] = {"answered": n, "correct": k}
    # matched coverage: the vote rule keeping the same number of problems as the checks rule
    n_p = out["P_checks_pass"]["answered"]
    ranked = sorted(b1l, key=lambda r: -top(r))
    cut = top(ranked[n_p - 1]) if n_p else 9
    above = [r for r in b1l if top(r) > cut]
    at = [r for r in b1l if top(r) == cut]
    need = n_p - len(above)
    acc_at = sum(r["correct"] for r in at) / len(at) if at else 0
    exp_k = sum(r["correct"] for r in above) + need * acc_at  # ties at the cut broken at random (expected value)
    L.append(f"\nSame coverage as the checks rule ({n_p} problems): the vote rule keeps the {len(above)} "
             f"problems with more than {cut} agreeing samples plus {need} of the {len(at)} with exactly {cut} "
             f"(ties broken at random): expected accuracy {exp_k / n_p:.1%}." if n_p else "")
    out["matched_coverage"] = {"n": n_p, "expected_acc": exp_k / n_p if n_p else None}
    # overlap: on the problems the checks rule answers, how does the vote do?
    pass_ids = [i for i in ids if not p[i].get("flagged")]
    both = [i for i in pass_ids if top(b1[i]) >= 5]
    L.append(f"\nOn the {len(pass_ids)} problems where every check passed: B1's majority answer is right on "
             f"{sum(b1[i]['correct'] for i in pass_ids)}, P's on {sum(p[i]['correct'] for i in pass_ids)}; "
             f"{len(both)} of them also have ≥5 agreeing samples.")
    text = "\n".join(L) + "\n"
    print(text)
    os.makedirs(os.path.join(ROOT, "exp14b"), exist_ok=True)
    open(os.path.join(ROOT, "exp14b", f"abstain_vote_{a.split}.md"), "w").write(text)
    json.dump(out, open(os.path.join(ROOT, "exp14b", f"abstain_vote_{a.split}.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
