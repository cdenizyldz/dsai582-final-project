"""Compact view of result files, for checking runs from the Colab page.

    python scripts/peek.py results/dev/P.jsonl [--full N]
"""
import json
import sys


def short(x, n=160):
    s = str(x).replace("\n", " | ")
    return s if len(s) <= n else s[:n] + "..."


def main(path, full=-1):
    recs = [json.loads(l) for l in open(path) if l.strip()]
    acc = sum(r["correct"] for r in recs) / max(1, len(recs))
    tok = sum(r["prompt_tokens"] + r["completion_tokens"] for r in recs) / max(1, len(recs))
    print(f"== {path}: n={len(recs)} acc={acc:.3f} tokens/problem={tok:.0f}")
    for i, r in enumerate(recs):
        line = (f"{r['id'][:28]:28s} pred={short(r['pred'], 14):14s} gold={short(r['gold'], 22):22s} "
                f"ok={int(r['correct'])} calls={r['calls']} gen={r['completion_tokens']}")
        if "first_correct" in r:
            line += f" first_ok={int(r['first_correct'])} flag={int(bool(r.get('flagged')))}"
        print(line)
        for t in r["trace"]:
            if isinstance(t, dict) and "attempt" in t:
                dim, lim = t.get("dim") or {}, t.get("lim") or {}
                print(f"   att{t['attempt']} value={short(t.get('value'), 14)} "
                      f"dim={dim.get('passed')} lim={lim.get('passed')} "
                      f"err={short(t.get('errors'), 150)}")
                msgs = (dim.get("messages") or []) + (lim.get("messages") or [])
                if msgs:
                    print(f"      msgs={short(msgs, 230)}")
            elif isinstance(t, dict) and "run" in t:
                run = t["run"] if isinstance(t["run"], dict) else {}
                print(f"   run ok={run.get('ok')} out={short(run.get('stdout', ''), 60)} "
                      f"err={short(run.get('stderr', ''), 120)}")
        if i == full:
            print("---- FULL TRACE ----")
            for t in r["trace"]:
                print(t if isinstance(t, str) else t.get("text", t))
                print("----")


if __name__ == "__main__":
    full = int(sys.argv[sys.argv.index("--full") + 1]) if "--full" in sys.argv else -1
    for p in sys.argv[1:]:
        if p.endswith(".jsonl"):
            main(p, full)
