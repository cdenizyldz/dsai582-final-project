"""Short demonstrations for the oral exam.

  python scripts/demo.py tools
      The two physics checks and the grader on a small example (Atwood machine).
      No GPU and no data needed.
  python scripts/demo.py replay --file results/test/P.jsonl --id Thermodynamics-3248
      Runs the tools again on the model replies stored in a result file and shows,
      attempt by attempt, what the tools found and the report the model received.
      No GPU needed. Without --id it lists the problems in the file.
  python scripts/demo.py agent --split dev --n 1
      Runs the agent live on the first problem(s) of a split and prints the same
      view. Needs a GPU with vLLM (Colab) and the data files (stage.sh setup).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import textwrap

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from physcheck.dimensions import check_dimensions  # noqa: E402
from physcheck.grader import grade  # noqa: E402
from physcheck.limits import check_limits  # noqa: E402
from physcheck.methods import _report, evaluate_attempt  # noqa: E402

CHECKS = {"P": (True, True), "P-D": (True, False), "P-L": (False, True), "P-0": (False, False)}


def line(title=""):
    print("\n" + ("-- " + title + " ").ljust(78, "-"))


def show_check(name, report):
    status = "PASS" if report["passed"] else "FAIL"
    print(f"  {name}: {status}")
    for m in report.get("messages", []):
        print("     " + m)


def cmd_tools(_args):
    units = {"m1": "kg", "m2": "kg", "g": "m/s^2"}
    limits = [{"symbol": "m2", "to": "0", "expected": "g", "why": "m1 falls freely"},
              {"symbol": "m1", "to": "m2", "expected": "0", "why": "equal masses balance"}]
    print("Atwood machine: masses m1 > m2 over a pulley. Wanted: the acceleration, in m/s^2.")
    print("Units of the symbols:", units)
    print("Limiting cases the agent would propose:")
    for c in limits:
        print(f"  {c['symbol']} -> {c['to']}: result should become {c['expected']}  ({c['why']})")
    for label, expr in [("right formula", "(m1 - m2)*g/(m1 + m2)"),
                        ("forgot to divide by a mass", "(m1 - m2)*g"),
                        ("adds a mass to an acceleration", "(m1 - g)/(m1 + m2)"),
                        ("right units, wrong physics", "m1*g/(m1 + m2)")]:
        line(f"{label}: a = {expr}")
        show_check("dimension check", check_dimensions(expr, units, "m/s^2"))
        show_check("limit check", check_limits(expr, limits, list(units)))
    line("grader: correct if within 1 % of the gold answer")
    for pred, gold in [("9.105", r"\boxed{9.1}"), ("1135.9", r"\boxed{1.1 \times 10^{3}}"),
                       ("7.07", r"\boxed{5\sqrt{2}}"), ("0.000251", r"\boxed{2.513 \times 10^{-4}}")]:
        print(f"  answer {pred:>9}  gold {gold:<28} -> {'correct' if grade(pred, gold, 'NV') else 'wrong'}")


def load_items(split_hint):
    for path in (f"data/{split_hint}.jsonl", f"results/{split_hint}.jsonl",
                 f"results/{split_hint}_items.jsonl"):  # the last one has no problem text
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return {it["id"]: it for it in map(json.loads, f)}
    return {}


def show_attempts(rec, item, use_dim, use_lim, rerun, full):
    for t in rec["trace"]:
        line(f"attempt {t['attempt']}" + (" (reused from P)" if t.get("reused") else ""))
        text = t["text"]
        print(text if full else textwrap.shorten(text.replace("\n", " "), 600, placeholder=" ..."))
        att = evaluate_attempt(text, item, use_dim, use_lim) if rerun else t
        print()
        print(f"  boxed answer: {att.get('boxed')}   formula: {att.get('expr')}")
        print(f"  formula value: {att.get('formula_value')}   agrees with the box: {att.get('agree')}")
        if att.get("filled"):
            print(f"  constants filled in by the harness: {att['filled']}")
        for e in att.get("errors", []):
            print("  error: " + e)
        if att.get("dim"):
            show_check("dimension check", att["dim"])
        if att.get("lim"):
            show_check("limit check", att["lim"])
        print(f"  all checks that count for this condition passed: {att.get('passed')}")
        if not att.get("passed"):
            print("  report sent back to the model:")
            print(textwrap.indent(_report(att, use_dim, use_lim), "    "))
    line("result")
    print(f"  final answer {rec['pred']} (attempt {rec.get('chosen_attempt')}), gold {rec['gold']}, "
          f"{'correct' if grade(rec['pred'], rec['gold'], 'NV') else 'wrong'}")


def cmd_replay(args):
    with open(args.file, encoding="utf-8") as f:
        recs = {r["id"]: r for r in map(json.loads, f)}
    if not args.id:
        for i, r in recs.items():
            print(f"{i:40s} pred {r['pred']}  correct {r.get('correct')}  attempts {len(r['trace'])}")
        return
    rec = recs[args.id]
    use_dim, use_lim = CHECKS[rec["method"]]
    split = os.path.basename(os.path.dirname(os.path.abspath(args.file)))
    item = load_items(split).get(args.id)
    if item is None:  # no data file: the plan's own target unit is used
        print("(no data file found; the target unit is taken from the plan)")
        item = {"id": args.id, "unit": "", "problem": ""}
    else:
        line("problem")
        if item.get("problem"):
            print(textwrap.fill(item["problem"], 78))
        print(f"wanted unit: {item.get('unit') or '(none)'}   gold: {item['answer']}")
    show_attempts(rec, item, use_dim, use_lim, rerun=True, full=args.full)


def cmd_agent(args):
    from physcheck import data
    from physcheck.llm import LLM
    from physcheck.methods import agent
    items = data.load_split(args.split)
    items = [it for it in items if it["id"] == args.id] if args.id else items[:args.n]
    llm = LLM()
    use_dim, use_lim = CHECKS[args.method]
    for rec, item in zip(agent(items, llm, use_dim, use_lim), items):
        rec["gold"] = item["answer"]
        line(f"problem {item['id']}")
        print(textwrap.fill(item["problem"], 78))
        show_attempts(rec, item, use_dim, use_lim, rerun=False, full=args.full)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("tools")
    r = sub.add_parser("replay")
    r.add_argument("--file", default="results/test/P.jsonl")
    r.add_argument("--id")
    r.add_argument("--full", action="store_true", help="print the whole model reply")
    a = sub.add_parser("agent")
    a.add_argument("--split", default="dev")
    a.add_argument("--n", type=int, default=1)
    a.add_argument("--id")
    a.add_argument("--method", default="P", choices=list(CHECKS))
    a.add_argument("--full", action="store_true")
    args = ap.parse_args()
    {"tools": cmd_tools, "replay": cmd_replay, "agent": cmd_agent}[args.cmd](args)


if __name__ == "__main__":
    main()
