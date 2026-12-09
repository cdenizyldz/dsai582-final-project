"""Copy the analysis results into the paper.

    python scripts/fill_paper.py RESULTS_DIR

reads RESULTS_DIR/test/stats.json (and dev/ for k), writes paper/numbers.tex
(one LaTeX macro per number quoted in the text) and copies the generated
tables and the accuracy-vs-tokens figure to paper/generated/.
"""
from __future__ import annotations

import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAMES = {"B0": "BZero", "B1": "BOne", "B2": "BTwo", "B3": "BThree", "B4": "BFour",
         "P": "P", "P-D": "PD", "P-L": "PL", "P-0": "PZero"}


UNUSABLE = {"no readable JSON plan": "Plan", "no formula code": "Code",
            "formula code indented (IndentationError)": "Indent",
            "formula program failed": "Program", "formula keeps symbols without a value": "Symbols",
            "plan value not a number": "Value", "unit not readable": "Unit",
            "other tool error": "Other", "no answer": "NoAnswer", "formula gave no value": "NoValue"}
ERROR_TYPES = {"principle or model": "Principle", "setup or sign": "Setup", "algebra": "Algebra",
               "arithmetic": "Arithmetic", "units": "Units", "misreading": "Misreading",
               "other": "Other"}


def pct(x: float) -> str:
    return f"{100 * x:.1f}\\%"


def main(results: str) -> None:
    out = os.path.join(ROOT, "paper", "generated")
    os.makedirs(out, exist_ok=True)
    macros = {}
    test = json.load(open(os.path.join(results, "test", "stats.json")))
    macros["NTest"] = str(test["n"])
    for name, s in test["summary"].items():
        n = NAMES.get(name)
        if not n:
            continue
        macros[f"Acc{n}"] = pct(s["acc"])
        macros[f"Lo{n}"] = pct(s["lo"])
        macros[f"Hi{n}"] = pct(s["hi"])
        macros[f"Tok{n}"] = f"{s['tokens']:,.0f}"
        macros[f"Calls{n}"] = f"{s['calls']:.2f}"
        macros[f"Sec{n}"] = f"{s['seconds']:.1f}"
        if "no_answer" in s:
            macros[f"NoAns{n}"] = pct(s["no_answer"])
    for row in test["paired"]:
        n = NAMES[row["baseline"]]
        macros[f"Diff{n}"] = f"{100 * row['diff']:+.1f}"
        macros[f"DiffLo{n}"] = f"{100 * row['lo']:+.1f}"
        macros[f"DiffHi{n}"] = f"{100 * row['hi']:+.1f}"
        macros[f"POnly{n}"] = str(row["only_P"])
        macros[f"BOnly{n}"] = str(row["only_base"])
        macros[f"Pval{n}"] = f"{row['p']:.3f}"
        macros[f"Pholm{n}"] = f"{row['p_holm']:.3f}"
    for name, st in test["agents"].items():
        n = NAMES.get(name)
        if not n:
            continue
        macros[f"FirstAcc{n}"] = pct(st["first_acc"])
        macros[f"Answered{n}"] = pct(st["answered"])
        macros[f"Revised{n}"] = str(st["revised"])
        macros[f"Repair{n}"] = str(st["repair"])
        macros[f"Harm{n}"] = str(st["harm"])
        macros[f"Coverage{n}"] = pct(st["coverage"])
        macros[f"SelAcc{n}"] = pct(st["selective_acc"]) if st["selective_acc"] == st["selective_acc"] else "n/a"
        macros[f"Changed{n}"] = str(st.get("answer_changed", "n/a"))
        macros[f"LaterRight{n}"] = str(st.get("later_right", "n/a"))
        macros[f"BaseErr{n}"] = pct(st["base_error_rate"]) if "base_error_rate" in st else "n/a"
        macros[f"Agree{n}"] = pct(st["agree"]) if st.get("agree") == st.get("agree") else "n/a"
        macros[f"Plain{n}"] = pct(st["plain"]) if st.get("plain") == st.get("plain") else "n/a"
        macros[f"NUsable{n}"] = str(round(st["answered"] * test["n"]))
        if "unusable" in st:  # why first attempts could not be checked
            for kind, key in UNUSABLE.items():
                macros[f"Un{key}{n}"] = str(st["unusable"].get(kind, 0))
            macros[f"NoBoxed{n}"] = str(st.get("no_boxed", 0))
        if "same_first_as_P" in st:
            macros[f"SameFirst{n}"] = str(st["same_first_as_P"])
            macros[f"Differs{n}"] = str(st["final_differs_from_P"])
        for label, key in [("dimension check", "Dim"), ("limit check", "Lim"), ("either check", "Any"),
                           ("formula mismatch", "Mis"), ("any signal", "Sig")]:
            d = st["detectors"].get(label)
            if not d:
                continue
            macros[f"Fire{key}{n}"] = pct(d["fire_rate"])
            macros[f"Prec{key}{n}"] = pct(d["precision"]) if d["precision"] == d["precision"] else "n/a"
            macros[f"Rec{key}{n}"] = pct(d["recall"]) if d["recall"] == d["recall"] else "n/a"
            lift = d.get("lift", float("nan"))
            macros[f"Lift{key}{n}"] = f"{lift:.2f}" if lift == lift else "n/a"
    for name, accs in test.get("tolerance", {}).items():
        n = NAMES.get(name)
        if n:
            macros[f"AccTwo{n}"] = pct(accs["2"])
            macros[f"AccFive{n}"] = pct(accs["5"])
    dev_path = os.path.join(results, "dev", "stats.json")
    if os.path.exists(dev_path):
        dev = json.load(open(dev_path))
        for name, s in dev["summary"].items():
            n = NAMES.get(name)
            if n:
                macros[f"DevAcc{n}"] = pct(s["acc"])
                macros[f"DevTok{n}"] = f"{s['tokens']:,.0f}"
    k_path = os.path.join(results, "k.json")
    if os.path.exists(k_path):
        macros["KSamples"] = str(json.load(open(k_path))["k"])
    labels = os.path.join(results, "labels_summary.json")  # written by scripts/labels.py score
    if os.path.exists(labels):
        lab = json.load(open(labels))
        macros.update({k: str(v) for k, v in lab.items()
                       if k in ("NAudit", "AuditAgree", "NLabelled", "NRelabel", "RelabelAgree",
                                "RelabelKappa")})
        for etype, key in ERROR_TYPES.items():
            c = lab.get("by_type", {}).get(etype, {})
            macros[f"TaxN{key}"] = str(c.get("n", 0))
            macros[f"TaxChecked{key}"] = str(c.get("ran", 0))
            macros[f"TaxDim{key}"] = str(c.get("dim", 0))
            macros[f"TaxLim{key}"] = str(c.get("lim", 0))
            macros[f"TaxPRight{key}"] = str(c.get("P_correct", 0))
    reeval = os.path.join(results, "test", "reeval_P.json")  # written by scripts/reeval.py
    if os.path.exists(reeval):
        re_ = json.load(open(reeval))
        macros["ReUsableFrozen"] = str(re_["frozen"]["usable"])
        macros["ReUsableFixed"] = str(re_["fixed"]["usable"])
        macros["RePassedFrozen"] = str(re_["frozen_passed"])
        macros["RePassedFixed"] = str(re_["fixed"]["passed"])
        for label, key in [("dimension check", "Dim"), ("limit check", "Lim"),
                           ("formula mismatch", "Mis")]:
            d = re_["fixed"]["detectors"][label]
            macros[f"ReLift{key}"] = f"{d['lift']:.2f}" if d["lift"] == d["lift"] else "n/a"
            macros[f"RePrec{key}"] = pct(d["precision"]) if d["precision"] == d["precision"] else "n/a"
    det = os.path.join(results, "determinism.json")  # written by scripts/determinism.py
    if os.path.exists(det):
        d = json.load(open(det))
        macros.update({"DetN": str(d["n"]), "DetSameText": str(d["same_text"]),
                       "DetSamePred": str(d["same_pred"]), "DetSameGrade": str(d["same_grade"])})
    extra = os.path.join(results, "paper_extra.json")  # NPool, GPU, ...
    if os.path.exists(extra):
        macros.update({k: str(v) for k, v in json.load(open(extra)).items()})
    with open(os.path.join(ROOT, "paper", "numbers.tex"), "w") as f:
        f.write("% generated by scripts/fill_paper.py from the results directory\n")
        for k, v in sorted(macros.items()):
            f.write(f"\\newcommand{{\\{k}}}{{{v}}}\n")
    for src, dst in [("test/tables.tex", "tables_test.tex"), ("dev/tables.tex", "tables_dev.tex"),
                     ("test/acc_vs_tokens.png", "acc_vs_tokens.png"),
                     ("labels_table.tex", "labels_table.tex")]:
        path = os.path.join(results, src)
        if os.path.exists(path):
            shutil.copy(path, os.path.join(out, dst))
    print(f"wrote {len(macros)} macros to paper/numbers.tex")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "results"))
