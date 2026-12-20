"""Spreadsheets for the two hand-labelling tasks, and their scoring.

  python scripts/labels.py make RESULTS_DIR OUT_DIR
      grader_audit.xlsx    from RESULTS_DIR/dev/grader_audit.csv   (100 grader decisions)
      error_labels.xlsx    from RESULTS_DIR/test/errors_to_label.csv (wrong B0 answers; with the
                           problem text and reference solution when data/test.jsonl is present)
      error_relabel.xlsx   30 of the same answers in a new order, for the relabelling
  Both sheets are blind: the grader's verdict and the checks that fired are not shown.

  python scripts/labels.py score RESULTS_DIR OUT_DIR
      grader agreement, error-type counts, relabel agreement (Cohen's kappa) and the
      cross-table of error types against the checks that fired in P;
      writes RESULTS_DIR/labels_summary.json (read by scripts/fill_paper.py).
"""
from __future__ import annotations

import csv
import json
import os
import random
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

ERROR_TYPES = ["principle or model", "setup or sign", "algebra", "arithmetic", "units",
               "misreading", "other"]
GUIDE = [
    ("principle or model", "Wrong physical law or model: e.g. energy conserved where friction acts, "
     "wrong formula for the moment of inertia, adiabatic treated as isothermal."),
    ("setup or sign", "Right principle, wrong set-up: wrong direction or sign, wrong reference "
     "frame, a force or term left out, wrong geometry."),
    ("algebra", "Right equations, wrong symbolic manipulation: solving, substituting, simplifying."),
    ("arithmetic", "Right formula, wrong number: calculation slip, wrong power of ten, rounding."),
    ("units", "Unit or conversion error: g instead of kg, degrees instead of radians, "
     "Celsius instead of kelvin, answer in the wrong unit."),
    ("misreading", "The problem was read wrongly: wrong given value, answered a different "
     "question, ignored a condition."),
    ("other", "None of the above (explain in notes), including a truncated or missing answer."),
]
SEED = 2026705036
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_CELL = 32000  # a spreadsheet cell holds at most 32,767 characters


def _jsonl(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return {r["id"]: r for r in map(json.loads, f)}


def _cell(text):
    text = text or ""
    return text if len(text) <= MAX_CELL else text[:MAX_CELL] + " [cut]"


def read_csv(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def sheet(wb, title, header, rows, widths, choice_col=None, choices=None):
    ws = wb.create_sheet(title)
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths):
        ws.column_dimensions[chr(65 + i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    if choice_col:
        dv = DataValidation(type="list", formula1='"' + ",".join(choices) + '"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{choice_col}2:{choice_col}{len(rows) + 1}")
    ws.freeze_panes = "A2"
    return ws


def _around_box(text, width=260):
    i = (text or "").rfind("\\boxed")
    return text[-width:] if i < 0 else text[max(0, i - width):i + 60]


def evidence(rec):
    """The part of a stored run that shows where the final answer came from."""
    method, trace = rec["method"], rec["trace"]
    if method in ("B0", "B2"):
        texts = [t for t in trace if isinstance(t, str) and "\\boxed" in t]
        return _around_box(texts[-1] if texts else (trace[-1] if trace else ""))
    if method == "B1":
        from physcheck.grader import last_boxed
        return "answers of the samples: " + ", ".join(str(last_boxed(t)) for t in trace)
    if method in ("B3", "B4"):
        runs = [t for t in trace if isinstance(t, dict)]
        last = runs[-1] if runs else {}
        run = last.get("run") if isinstance(last.get("run"), dict) else {}
        return ("program output: " + (run.get("stdout") or "")[-200:] +
                ("\nerror: " + (run.get("stderr") or "")[-200:] if run.get("stderr") else ""))
    att = trace[rec.get("chosen_attempt") or 0] if trace else {}
    return _around_box(att.get("text", ""))


def make(results, out):
    os.makedirs(out, exist_ok=True)
    audit_csv = os.path.join(results, "dev", "grader_audit.csv")
    if os.path.exists(audit_csv):
        rows = read_csv(audit_csv)
        recs = {}
        for name in {r["condition"] for r in rows}:
            path = os.path.join(results, "dev", f"{name}.jsonl")
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    recs[name] = {r["id"]: r for r in map(json.loads, f)}
        for r in rows:
            rec = recs.get(r["condition"], {}).get(r["id"])
            if rec:
                r["end_of_output"] = evidence(rec)
        wb = Workbook()
        wb.remove(wb.active)
        sheet(wb, "audit", ["row", "condition", "problem id", "gold answer", "model's final answer",
                            "where the answer comes from", "is the final answer correct? (yes/no/unsure)"],
              [[i + 1, r["condition"], r["id"], r["gold"], r["prediction"], r["end_of_output"], ""]
               for i, r in enumerate(rows)], [6, 10, 28, 22, 18, 70, 18], "G", ["yes", "no", "unsure"])
        g = wb.create_sheet("how to")
        g.append(["For each row decide yourself whether the model's final answer is correct: within 1 % "
                  "of the gold answer, after reading both as numbers (fractions, powers of ten). "
                  "Look at the end of the output when the extracted answer looks odd. "
                  "The grader's own verdict is hidden; the score script compares the two."])
        g.column_dimensions["A"].width = 120
        g["A1"].alignment = Alignment(wrap_text=True)
        wb.save(os.path.join(out, "grader_audit.xlsx"))
        print("wrote grader_audit.xlsx", len(rows), "rows")
    err_csv = os.path.join(results, "test", "errors_to_label.csv")
    if os.path.exists(err_csv):
        rows = read_csv(err_csv)
        # The full B0 solution (the CSV keeps only its end) and, when the problem file is present
        # locally (data/ is not in the repository), the problem text and the reference solution.
        b0 = _jsonl(os.path.join(results, "test", "B0.jsonl"))
        items = _jsonl(os.path.join(ROOT, "data", "test.jsonl"))
        for r in rows:
            rec = b0.get(r["id"])
            if rec and rec.get("trace") and isinstance(rec["trace"][0], str):
                r["b0_solution"] = rec["trace"][0]
            item = items.get(r["id"], {})
            r["problem"] = item.get("problem", "(not in the repository: see UGPhysics under this id)")
            r["reference"] = item.get("solution", "")
        for name, subset in (("error_labels.xlsx", rows),
                             ("error_relabel.xlsx", random.Random(SEED).sample(rows, min(30, len(rows))))):
            wb = Workbook()
            wb.remove(wb.active)
            sheet(wb, "label", ["problem id", "subject", "problem", "reference solution", "B0 solution",
                                "gold answer", "B0 answer", "error type", "notes"],
                  [[r["id"], r["subject"], _cell(r["problem"]), _cell(r["reference"]),
                    _cell(r["b0_solution"]), r["gold"], r["b0_answer"], "", ""]
                   for r in subset], [22, 14, 50, 50, 70, 14, 14, 20, 30], "H", ERROR_TYPES)
            g = wb.create_sheet("error types")
            g.append(["error type", "meaning"])
            for t, d in GUIDE:
                g.append([t, d])
            g.column_dimensions["A"].width = 20
            g.column_dimensions["B"].width = 110
            g.append([])
            g.append(["rule", "Pick the FIRST error in the solution; later errors usually follow from it."])
            wb.save(os.path.join(out, name))
            print(f"wrote {name}", len(subset), "rows")


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb.get(k, 0) for k in ca) / n ** 2
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def col(path, sheet_name, key_col, val_col):
    """{key: value} from two columns of a sheet; a column is a 0-based index or a header name."""
    ws = load_workbook(path)[sheet_name]
    header = [c.value for c in ws[1]]
    key_col, val_col = (header.index(c) if isinstance(c, str) else c for c in (key_col, val_col))
    out = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row[key_col] is not None and row[val_col] not in (None, ""):
            out[row[key_col]] = str(row[val_col]).strip()
    return out


def score(results, out):
    summary = {}
    audit_xlsx = os.path.join(out, "grader_audit.xlsx")
    if os.path.exists(audit_xlsx):
        rows = read_csv(os.path.join(results, "dev", "grader_audit.csv"))
        human = col(audit_xlsx, "audit", 0, 6)
        judged = [(r, human[i + 1]) for i, r in enumerate(rows) if human.get(i + 1) in ("yes", "no")]
        agree = sum((h == "yes") == (r["grader_says_correct"] == "True") for r, h in judged)
        summary["audit_human"] = {str(k): v for k, v in human.items()}  # row -> the hand verdict
        summary["NAudit"] = len(judged)
        summary["AuditAgree"] = f"{100 * agree / max(1, len(judged)):.0f}\\%"
        summary["audit_disagreements"] = [{"id": r["id"], "condition": r["condition"], "gold": r["gold"],
                                           "prediction": r["prediction"], "human": h}
                                          for r, h in judged if (h == "yes") != (r["grader_says_correct"] == "True")]
    lab_xlsx = os.path.join(out, "error_labels.xlsx")
    if os.path.exists(lab_xlsx):
        rows = {r["id"]: r for r in read_csv(os.path.join(results, "test", "errors_to_label.csv"))}
        labels = col(lab_xlsx, "label", "problem id", "error type")
        summary["labels"] = labels  # problem id -> error type (the sheets hold problem texts and stay private)
        summary["NLabelled"] = len(labels)
        summary["error_types"] = dict(Counter(labels.values()))
        table = {}
        for i, t in labels.items():
            r = rows[i]
            cell = table.setdefault(t, {"n": 0, "ran": 0, "dim": 0, "lim": 0, "either": 0,
                                        "P_correct": 0})
            dim, lim = r["P_dim_fired"] == "True", r["P_lim_fired"] == "True"
            cell["n"] += 1
            cell["ran"] += r["P_dim_fired"] in ("True", "False") or r["P_lim_fired"] in ("True", "False")
            cell["dim"] += dim
            cell["lim"] += lim
            cell["either"] += dim or lim
            cell["P_correct"] += r["P_correct"] == "True"
        summary["by_type"] = table
        rel_xlsx = os.path.join(out, "error_relabel.xlsx")
        if os.path.exists(rel_xlsx):
            again = col(rel_xlsx, "label", "problem id", "error type")
            summary["relabels"] = again
            both = [i for i in again if i in labels]
            if both:
                summary["NRelabel"] = len(both)
                summary["RelabelAgree"] = f"{100 * sum(labels[i] == again[i] for i in both) / len(both):.0f}\\%"
                summary["RelabelKappa"] = f"{kappa([labels[i] for i in both], [again[i] for i in both]):.2f}"
    if summary.get("by_type"):  # LaTeX table for the paper (copied by scripts/fill_paper.py)
        t = ["% generated by scripts/labels.py score", "\\begin{table}[t]\\centering",
             "\\caption{Hand-labelled error types of wrong chain-of-thought (B0) answers, and how often "
             "the agent's checks could run (Checked) and fired on the same problems (first attempt of P), "
             "and how many of them P answered correctly.}",
             "\\label{tab:taxonomy}\\small\\setlength{\\tabcolsep}{3.5pt}", "\\begin{tabular}{@{}lrrrrr@{}}", "\\toprule",
             "Error type & $n$ & Checked & Dim. fired & Limit fired & P right \\\\", "\\midrule"]
        for name in ERROR_TYPES:
            c = summary["by_type"].get(name)
            if c:
                t.append(f"{name} & {c['n']} & {c['ran']} & {c['dim']} & {c['lim']} & "
                         f"{c['P_correct']} \\\\")
        t += ["\\bottomrule", "\\end{tabular}", "\\end{table}", ""]
        with open(os.path.join(results, "labels_table.tex"), "w") as f:
            f.write("\n".join(t))
    path = os.path.join(results, "labels_summary.json")
    with open(path, "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    cmd, results, out = sys.argv[1], sys.argv[2], sys.argv[3]
    {"make": make, "score": score}[cmd](results, out)
