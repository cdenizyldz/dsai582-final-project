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
from collections import Counter
from math import comb

import numpy as np

from physcheck.grader import grade, last_boxed, numbers_match, parse_number

RNG = np.random.default_rng(2026705036)
BASELINE_ORDER = ["B0", "B1", "B2", "B3", "B4"]
TOLERANCES = (0.5, 1, 2, 5)  # percent


def load(split_dir):
    """All runs of a split. Answers are graded again with the current grader, so a
    grader fix made after a run applies to every condition alike."""
    runs = {}
    for path in sorted(glob.glob(os.path.join(split_dir, "*.jsonl"))):
        name = os.path.basename(path)[:-6]
        with open(path, encoding="utf-8") as f:
            recs = [json.loads(line) for line in f]
        for r in recs:
            r["correct"] = grade(r["pred"], r["gold"], "NV")
            if "first_pred" in r:
                r["first_correct"] = grade(r["first_pred"], r["gold"], "NV")
        runs[name] = {r["id"]: r for r in recs}
    return runs


def boot_ci(x, n_boot=5000):
    x = np.asarray(x, float)
    idx = RNG.integers(0, len(x), (n_boot, len(x)))
    m = x[idx].mean(1)
    return np.percentile(m, 2.5), np.percentile(m, 97.5)


def wilson(k, n, z=1.96):
    """Wilson 95% interval for k successes in n trials (no random draws)."""
    if not n:
        return float("nan"), float("nan")
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return float(c - h), float(c + h)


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


DETECTORS = ("dimension check", "limit check", "either check", "formula mismatch", "any signal")


def first_attempt_signals(first):
    """What the tools said about each first attempt. `usable`: the attempt gave an answer
    and a formula that ran, so the checks could judge it; detector statistics use these."""
    usable = np.array([t.get("value") is not None and not t.get("errors")
                       and t.get("formula_value", t.get("value")) is not None for t in first])
    dim = np.array([not (t.get("dim") or {}).get("passed", False) for t in first])
    lim = np.array([not (t.get("lim") or {}).get("passed", False) for t in first])
    mis = np.array([t.get("agree") is False for t in first])
    return {"usable": usable, "dimension check": dim, "limit check": lim,
            "either check": dim | lim, "formula mismatch": mis, "any signal": dim | lim | mis,
            "plain": np.array([bool(t.get("plain")) for t in first]),
            "lim_noeval": np.array([bool((t.get("lim") or {}).get("error")) or any(
                "error" in c for c in (t.get("lim") or {}).get("cases", [])) for t in first])}


def lift_ci(fired, wrong, n_boot=5000, seed=2026705037):
    """Bootstrap 95% interval for lift (problems resampled). Own generator, so the
    module RNG (and with it the exported sheets) is unchanged."""
    fired, wrong = np.asarray(fired, bool), np.asarray(wrong, bool)
    if not len(fired):
        return float("nan"), float("nan")
    idx = np.random.default_rng(seed).integers(0, len(fired), (n_boot, len(fired)))
    f, w = fired[idx], wrong[idx]
    nf, base = f.sum(1), w.mean(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        lift = np.where(nf > 0, (f & w).sum(1) / np.maximum(nf, 1), np.nan) / base
    lift = lift[np.isfinite(lift)]
    return (float(np.percentile(lift, 2.5)), float(np.percentile(lift, 97.5))) if len(lift) else \
        (float("nan"), float("nan"))


def detection(sig, wrong):
    """Each signal as a detector of wrong first answers, on the usable first attempts.
    Lift = precision / base error rate (1 = no better than flagging at random), with a
    bootstrap 95% interval; fire rates on wrong and on right answers are also given."""
    u = sig["usable"]
    base = float(wrong[u].mean()) if u.any() else float("nan")
    out = {}
    for label in DETECTORS:
        d = detector_stats(sig[label][u], wrong[u]) if u.any() else \
            {"fire_rate": float("nan"), "precision": float("nan"), "recall": float("nan"),
             "fired": 0, "wrong": 0}
        d = {k: float(v) for k, v in d.items()}
        d["lift"] = d["precision"] / base if base and base == base else float("nan")
        d["lift_lo"], d["lift_hi"] = lift_ci(sig[label][u], wrong[u])
        right = u & ~wrong
        d["fire_on_right"] = float(sig[label][right].mean()) if right.any() else float("nan")
        out[label] = d
    return out, base


def same_answer(a, b):
    """Two stored predictions give the same number (within the grading tolerance)."""
    va, vb = parse_number(a), parse_number(b)
    if va is None or vb is None:
        return va is None and vb is None
    return numbers_match(va, vb)


def failure_kind(t):
    """Why the checks could not judge an attempt (None: they could)."""
    errs = t.get("errors") or []
    for prefix, kind in [("could not read the JSON plan", "no readable JSON plan"),
                         ("no ```python block", "no formula code"),
                         ("IndentationError", "formula code indented (IndentationError)"),
                         ("the program failed", "formula program failed"),
                         ("symbols that have no value", "formula keeps symbols without a value"),
                         ("must be a number", "plan value not a number"),
                         ("is not readable", "unit not readable")]:
        if any(prefix in e for e in errs):
            return kind
    if errs:
        return "other tool error"
    if t.get("value") is None:
        return "no answer"
    if t.get("formula_value", t.get("value")) is None:
        return "formula gave no value"
    return None


def analyze(split_dir):
    runs = load(split_dir)
    ids = sorted(set.intersection(*[set(r) for r in runs.values()]))
    lines = [f"# Results ({os.path.basename(split_dir)}, {len(ids)} problems)\n"]

    # ---- RQ1: accuracy and compute
    lines += ["## Accuracy and compute\n",
              "| condition | accuracy | 95% CI | tokens/problem | calls/problem | s/problem | no number |",
              "|---|---|---|---|---|---|---|"]
    summary = {}
    for name, recs in runs.items():
        acc = [recs[i]["correct"] for i in ids]
        tok = np.mean([recs[i]["prompt_tokens"] + recs[i]["completion_tokens"] for i in ids])
        gen = np.mean([recs[i]["completion_tokens"] for i in ids])
        calls = np.mean([recs[i]["calls"] for i in ids])
        sec = np.mean([recs[i].get("wall_seconds", 0) for i in ids])
        lo, hi = boot_ci(acc)
        summary[name] = {"acc": float(np.mean(acc)), "lo": float(lo), "hi": float(hi),
                         "tokens": float(tok), "gen_tokens": float(gen), "calls": float(calls),
                         "seconds": float(sec), "n": len(ids),
                         "no_answer": float(np.mean([parse_number(recs[i]["pred"]) is None
                                                     for i in ids]))}
        lines.append(f"| {name} | {np.mean(acc):.3f} | [{lo:.3f}, {hi:.3f}] | {tok:.0f} "
                     f"(gen {gen:.0f}) | {calls:.2f} | {sec:.1f} | "
                     f"{summary[name]['no_answer']:.3f} |")

    # ---- robustness: the same answers graded with other tolerances (1 % is pre-declared)
    tolerance = {}
    gold_num = {i: parse_number(last_boxed(r["gold"]) or r["gold"], allow_unit=False)
                for recs in runs.values() for i, r in recs.items()}
    lines += ["\n## Accuracy under other grading tolerances (1 % is the pre-declared rule)\n",
              "| condition | " + " | ".join(f"{t:g} %" for t in TOLERANCES) + " |",
              "|---|" + "---|" * len(TOLERANCES)]
    for name, recs in runs.items():
        accs = {}
        for t in TOLERANCES:
            accs[str(t)] = float(np.mean([numbers_match(parse_number(recs[i]["pred"]), gold_num[i],
                                                        t / 100) for i in ids]))
        tolerance[name] = accs
        lines.append(f"| {name} | " + " | ".join(f"{accs[str(t)]:.3f}" for t in TOLERANCES) + " |")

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
        paired_rows = [dict(zip(("baseline", "diff", "lo", "hi", "only_P", "only_base", "p"),
                                row), p_holm=float(pa)) for row, pa in zip(rows, adj)]
        lines += ["\n## P versus each baseline (paired by problem)\n",
                  "| baseline | P - baseline | 95% CI | only P right | only baseline right | p (McNemar) | p (Holm) |",
                  "|---|---|---|---|---|---|---|"]
        for (n, d, lo, hi, n01, n10, p), pa in zip(rows, adj):
            lines.append(f"| {n} | {d:+.3f} | [{lo:+.3f}, {hi:+.3f}] | {n01} | {n10} | {p:.3f} | {pa:.3f} |")

    # ---- RQ2 / RQ3 for every agent variant
    agent_stats = {}
    for name in [n for n in runs if n.startswith("P")]:
        recs = [runs[name][i] for i in ids]
        first = [r["trace"][0] for r in recs]
        wrong = np.array([not r.get("first_correct", False) for r in recs])
        sig = first_attempt_signals(first)
        answered = sig["usable"]
        kinds = Counter(k for k in map(failure_kind, first) if k)
        st = {"first_acc": float(1 - wrong.mean()), "answered": float(answered.mean()),
              "agree": float((~sig["formula mismatch"][answered]).mean()) if answered.any() else float("nan"),
              "plain": float(sig["plain"][answered].mean()) if answered.any() else float("nan"),
              "no_boxed": int(sum(t.get("boxed") is None for t in first)),
              "unusable": dict(kinds.most_common())}
        st["detectors"], base = detection(sig, wrong)
        if "B0" in runs:  # how often the agent's first number equals chain of thought's answer
            st["same_first_pred_as_B0"] = int(sum(same_answer(r.get("first_pred"), runs["B0"][i]["pred"])
                                                  for i, r in zip(ids, recs)))
        if name != "P" and "P" in runs:
            st["same_first_as_P"] = int(sum(runs["P"][i]["trace"][0].get("text") == t.get("text")
                                            for i, t in zip(ids, first)))
            st["final_differs_from_P"] = int(sum(
                not same_answer(runs["P"][i]["pred"], r["pred"]) for i, r in zip(ids, recs)))
        lines += [f"\n## {name}: checks as error detectors (first attempt)\n",
                  f"First-attempt accuracy {1 - wrong.mean():.3f}. The first attempt produced a "
                  f"usable answer and a formula that ran on {answered.mean():.3f} of problems. "
                  f"Statistics below use those "
                  f"{int(answered.sum())} answers; the limit check could not evaluate at least one "
                  f"case on {sig['lim_noeval'][answered].mean() if answered.any() else float('nan'):.3f} of them. "
                  f"The formula reproduces the boxed answer on {st['agree']:.3f} of them; "
                  f"plain-number formulas (uncheckable): {st['plain']:.3f}.\n",
                  "Why the other first attempts could not be checked: "
                  + (", ".join(f"{k} {v}" for k, v in kinds.most_common()) or "-")
                  + f". No boxed answer: {st['no_boxed']}.\n"]
        if "same_first_as_P" in st:
            lines.append(f"First reply identical to P's on {st['same_first_as_P']} problems; final "
                         f"answer differs from P's on {st['final_differs_from_P']}.\n")
        lines += ["| detector | fires on | precision | recall | lift |", "|---|---|---|---|---|"]
        for label, d in st["detectors"].items():
            lines.append(f"| {label} | {d['fire_rate']:.3f} ({int(d['fired'])}) | "
                         f"{fmt(d['precision'])} | {fmt(d['recall'])} | {fmt(d['lift'], 2)} |")
        revised = [r for r in recs if r["calls"] > 1]
        # revision replies that repeat the previous reply character for character
        rev_pairs = [(r["trace"][k - 1].get("text"), r["trace"][k].get("text"))
                     for r in recs for k in range(1, len(r["trace"]))]
        identical = sum(a == b for a, b in rev_pairs)
        repair = sum((not r["first_correct"]) and r["correct"] for r in revised)
        harm = sum(r["first_correct"] and not r["correct"] for r in revised)
        # did revisions change the answer at all? (the model may only edit its formula)
        changed = sum(any(t.get("value") is not None and r["trace"][0].get("value") is not None
                          and not numbers_match(t["value"], r["trace"][0]["value"])
                          for t in r["trace"][1:]) for r in revised)
        later_right = sum((not r["first_correct"]) and any(
            grade(None if t.get("value") is None else repr(t["value"]), r["gold"], "NV")
            for t in r["trace"][1:]) for r in revised)
        flagged = np.array([bool(r.get("flagged")) for r in recs])
        correct = np.array([r["correct"] for r in recs])
        cov = 1 - flagged.mean()
        sel = correct[~flagged].mean() if (~flagged).any() else float("nan")
        sel_n = int((~flagged).sum())
        sel_lo, sel_hi = wilson(int(correct[~flagged].sum()), sel_n)
        st.update({"revision_replies": len(rev_pairs), "identical_revisions": int(identical),
                   "revised": len(revised), "repair": int(repair), "harm": int(harm),
                   "answer_changed": int(changed), "later_right": int(later_right),
                   "base_error_rate": base,
                   "coverage": float(cov), "selective_acc": float(sel), "selective_n": sel_n,
                   "selective_lo": sel_lo, "selective_hi": sel_hi,
                   "acc": float(correct.mean())})
        agent_stats[name] = st
        lines.append(f"\nBase error rate of those answers: {base:.3f} (a useful detector has "
                     f"precision above it).")
        lines.append(f"\nRevised {len(revised)} problems: repaired (wrong->right) {repair}, "
                     f"harmed (right->wrong) {harm}. A revision changed the numerical answer on "
                     f"{changed} of them; on {later_right} a later attempt had the right answer "
                     f"when the first did not.")
        lines.append(f"{identical} of {len(rev_pairs)} revision replies repeated the previous reply "
                     f"character for character.")
        lines.append(f"Abstaining on flagged answers: coverage {cov:.3f}, accuracy on answered "
                     f"{fmt(sel)} (vs {correct.mean():.3f} answering all).")

    write_latex(split_dir, summary, paired_rows if "P" in runs else [], agent_stats, len(ids),
                tolerance)
    with open(os.path.join(split_dir, "summary.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(split_dir, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    plot(summary, os.path.join(split_dir, "acc_vs_tokens.png"))
    print("\n".join(lines))


ORDER = ["B0", "B1", "B2", "B3", "B4", "P-0", "P-D", "P-L", "P"]


def _ptex(p):
    """p-value for a LaTeX table: three decimals, or <0.001."""
    return "$<$0.001" if p < 0.0005 else f"{p:.3f}"


def write_latex(split_dir, summary, paired, agent_stats, n, tolerance=None):
    """tables.tex and numbers.tex for the paper (paper/ includes them)."""
    t = ["% generated by analyze.py", "\\begin{table}[t]\\centering",
         f"\\caption{{Accuracy and compute on the {os.path.basename(split_dir)} set ($n={n}$). "
         "Intervals: 95\\% bootstrap. Tokens: prompt + generated per problem (Gen.: generated "
         "only). Time: wall-clock seconds per problem on one T4 GPU, batched, tools included.}",
         "\\label{tab:main}\\footnotesize\\setlength{\\tabcolsep}{3.5pt}",
         "\\begin{tabular}{@{}lccrrrr@{}}", "\\toprule",
         "Cond. & Acc. & 95\\% CI & Tokens & Gen. & Calls & Time \\\\", "\\midrule"]
    for name in [m for m in ORDER if m in summary]:
        s = summary[name]
        bold = "\\textbf{" if name == "P" else "{"
        t.append(f"{bold}{name}}} & {s['acc']:.3f} & [{s['lo']:.3f}, {s['hi']:.3f}] & "
                 f"{s['tokens']:.0f} & {s['gen_tokens']:.0f} & {s['calls']:.2f} & "
                 f"{s['seconds']:.1f} \\\\")
    t += ["\\bottomrule", "\\end{tabular}", "\\end{table}", ""]
    if paired:
        t += ["\\begin{table}[t]\\centering",
              "\\caption{P versus each baseline, paired by problem: accuracy difference with "
              "paired-bootstrap 95\\% interval, discordant pairs, exact McNemar $p$ and "
              "Holm-adjusted $p$.}", "\\label{tab:paired}\\footnotesize\\setlength{\\tabcolsep}{3pt}",
              "\\begin{tabular}{@{}lcccccc@{}}", "\\toprule",
              "Baseline & $\\Delta$ & 95\\% CI & P only & B only & $p$ & $p_{\\mathrm{Holm}}$ \\\\",
              "\\midrule"]
        for r in paired:
            t.append(f"{r['baseline']} & {r['diff']:+.3f} & [{r['lo']:+.3f}, {r['hi']:+.3f}] & "
                     f"{r['only_P']} & {r['only_base']} & {_ptex(r['p'])} & {_ptex(r['p_holm'])} \\\\")
        t += ["\\bottomrule", "\\end{tabular}", "\\end{table}", ""]
    if agent_stats:
        t += ["\\begin{table}[t]\\centering",
              "\\caption{The checks as error detectors on P's first attempts that "
              "produced an answer and a formula that ran: share of answers on which the signal "
              "fired, precision (fired $\\Rightarrow$ wrong), recall (share of wrong answers it "
              "fired on), share of right answers it fired on, and lift (precision divided by the "
              "error rate of these answers; 1 = no better than chance) with a bootstrap 95\\% "
              "interval.}",
              "\\label{tab:detect}\\footnotesize\\setlength{\\tabcolsep}{3pt}",
              "\\begin{tabular}{@{}lcccccc@{}}", "\\toprule",
              "Signal & Fires & Prec. & Rec. & F. right & Lift & 95\\% CI \\\\", "\\midrule"]
        # P only: the ablations share P's first reply on the test set (summary.md has all)
        for name in [m for m in ORDER if m in agent_stats and m == "P"]:
            base = agent_stats[name].get("base_error_rate", float("nan"))
            for label, d in agent_stats[name]["detectors"].items():
                lift = d["precision"] / base if base and base == base else float("nan")
                t.append(f"{label} & {d['fire_rate']:.2f} & {fmt(d['precision'], 2)} & "
                         f"{fmt(d['recall'], 2)} & {fmt(d.get('fire_on_right'), 2)} & {fmt(lift, 2)} & "
                         f"[{fmt(d.get('lift_lo'), 2)}, {fmt(d.get('lift_hi'), 2)}] \\\\")
        t += ["\\bottomrule", "\\end{tabular}", "\\end{table}", ""]
    with open(os.path.join(split_dir, "tables.tex"), "w") as f:
        f.write("\n".join(t))
    with open(os.path.join(split_dir, "stats.json"), "w") as f:
        json.dump({"summary": summary, "paired": paired, "agents": agent_stats, "n": n,
                   "tolerance": tolerance or {}}, f, indent=2, default=float)


def plot(summary, path):
    """Accuracy against tokens. Baselines and agent conditions differ in colour and marker
    shape (so the figure also reads in grey); every point carries its name, and labels
    that would overlap are pushed apart vertically."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, ink2, grid = "#191919", "#666666", "#e3e3e3"
    styles = {False: ("#257de0", "o", "baselines"), True: ("#f47230", "s", "agent and ablations")}
    fig, ax = plt.subplots(figsize=(3.5, 2.5))
    for is_agent in (False, True):
        pts = [(s["tokens"], 100 * s["acc"]) for name, s in summary.items()
               if name.startswith("P") == is_agent]
        if pts:
            color, marker, label = styles[is_agent]
            ax.scatter(*zip(*pts), s=30, color=color, marker=marker, label=label,
                       edgecolors="white", linewidths=1.0, zorder=3)
    ax.set_xlabel("tokens per problem (prompt + generated)", fontsize=8, color=ink)
    ax.set_ylabel("accuracy (%)", fontsize=8, color=ink)
    ax.tick_params(labelsize=7, colors=ink2)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(ink2)
    ax.grid(color=grid, linewidth=0.6)
    ax.set_axisbelow(True)
    ys = [100 * s["acc"] for s in summary.values()]
    ax.set_ylim(min(ys) - 4, max(ys) + 6)
    ax.set_xlim(0, max(s["tokens"] for s in summary.values()) * 1.18)
    ax.legend(fontsize=7, frameon=False, loc="lower right", handletextpad=0.3)
    # direct labels, highest point first; move a label down while it overlaps a placed one
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    placed = []
    for name, s in sorted(summary.items(), key=lambda kv: -kv[1]["acc"]):
        dy = 3
        for _ in range(12):
            txt = ax.annotate(name, (s["tokens"], 100 * s["acc"]), textcoords="offset points",
                              xytext=(5, dy), fontsize=7, color=ink, va="center")
            box = txt.get_window_extent(renderer).expanded(1.05, 1.15)
            if not any(box.overlaps(b) for b in placed):
                break
            txt.remove()
            dy -= 8
        placed.append(box)
    fig.tight_layout(pad=0.3)
    fig.savefig(path, dpi=300)
    plt.close(fig)


def export_errors(split_dir, n_max=120):
    runs = load(split_dir)
    b0, p = runs.get("B0"), runs.get("P")
    rows = []
    for i, r in b0.items():
        if r["correct"]:
            continue
        pr = p.get(i) if p else None
        t = pr["trace"][0] if pr else {}
        dim, lim = t.get("dim") or {}, t.get("lim") or {}
        rows.append({
            "id": i, "subject": r["subject"], "gold": r["gold"], "b0_answer": r["pred"],
            "b0_solution": r["trace"][0][-2500:],
            # None: the check could not run on P's first attempt (no formula, unreadable unit)
            "P_dim_fired": None if not dim or dim.get("error") else not dim.get("passed", False),
            "P_lim_fired": None if not lim or lim.get("error") else not lim.get("passed", False),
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
