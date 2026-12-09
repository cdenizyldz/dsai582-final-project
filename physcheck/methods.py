"""The compared conditions (Table 1 of the proposal).

Every method takes a list of problems and the LLM and returns one record per
problem with: the final answer, token and call counts, and a trace.
Problems are processed in batches (all active problems send their next
request together) because that is how vLLM is fast; the logic per problem
is still sequential and easy to follow.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import textwrap
import time
from concurrent.futures import ThreadPoolExecutor
from collections import Counter

from . import prompts as P
import sympy

from .llm import Generation
from .grader import last_boxed, numbers_match, parse_number
from .runner import AGENT_EPILOGUE, agent_prologue, extract_agent_expr, run_python
from .units import WELL_KNOWN, clean_unit, harness_fixes, to_si

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKERS = min(8, os.cpu_count() or 2)  # tool calls of different problems run in parallel


def parallel(fn, args_list):
    """[fn(*args) for args in args_list], run in a few threads (the work is in subprocesses)."""
    with ThreadPoolExecutor(WORKERS) as pool:
        return list(pool.map(lambda a: fn(*a), args_list))


# ---------------------------------------------------------------- helpers
def new_record(item: dict, method: str) -> dict:
    return {"id": item["id"], "method": method, "subject": item["subject"],
            "pred": None, "prompt_tokens": 0, "completion_tokens": 0, "calls": 0,
            "trace": []}


def account(rec: dict, gens) -> None:
    for g in gens:
        rec["prompt_tokens"] += g.prompt_tokens
        rec["completion_tokens"] += g.completion_tokens
    rec["calls"] += 1


def msgs(user: str, history: list | None = None) -> list[dict]:
    return [{"role": "system", "content": P.SYSTEM}] + (history or []) + [
        {"role": "user", "content": user}]


def code_block(text: str, lang: str, must_match: str | None = None) -> str | None:
    """The last ```lang block of a reply.

    With `must_match` (a regex), the last block that matches it. Models often add a
    second ```python block that only holds the printed output ("104.3"), so the program
    is the last block that prints (PoT) or defines answer_expr (agent).
    """
    blocks = re.findall(rf"```{lang}\s*\n(.*?)```", text, re.DOTALL)
    if harness_fixes():  # a block nested under a list item is indented as a whole
        blocks = [textwrap.dedent(b) for b in blocks]
    if must_match:
        good = [b for b in blocks if re.search(must_match, b)]
        if good:
            return good[-1]
    return blocks[-1] if blocks else None


PRINTS = r"\bprint\s*\("
DEFINES_ANSWER = r"\bdef\s+answer\s*\(|\banswer_expr\s*="


def last_number_in(stdout: str) -> float | None:
    for line in reversed(stdout.strip().splitlines()):
        v = parse_number(line.strip())
        if v is not None:
            return v
    return None


def fmt(v: float | None) -> str | None:
    return None if v is None else repr(float(v))


# ---------------------------------------------------------------- B0, B1
def chain_of_thought(items, llm, max_tokens=1536):
    recs = [new_record(it, "B0") for it in items]
    outs = llm.chat([msgs(P.COT.format(problem=P.problem_block(it))) for it in items],
                    temperature=0.0, max_tokens=max_tokens)
    for rec, gens in zip(recs, outs):
        account(rec, gens)
        rec["pred"] = last_boxed(gens[0].text)
        rec["trace"].append(gens[0].text)
    return recs


def self_consistency(items, llm, k=5, temperature=0.7, max_tokens=1536):
    """B1: k samples, majority vote; numbers within 1 % count as the same answer."""
    recs = [new_record(it, "B1") for it in items]
    outs = llm.chat([msgs(P.COT.format(problem=P.problem_block(it))) for it in items],
                    n=k, temperature=temperature, max_tokens=max_tokens)
    for rec, gens in zip(recs, outs):
        account(rec, gens)
        rec["calls"] = k  # one call per sample
        values = [parse_number(last_boxed(g.text)) for g in gens]
        values = [v for v in values if v is not None]
        rec["trace"] = [g.text for g in gens]
        if values:
            clusters: list[list[float]] = []
            for v in values:
                for c in clusters:
                    if numbers_match(v, c[0]):
                        c.append(v)
                        break
                else:
                    clusters.append([v])
            best = max(clusters, key=len)
            rec["pred"] = fmt(best[0])
            rec["votes"] = [len(c) for c in clusters]
    return recs


# ---------------------------------------------------------------- B2
def self_refine(items, llm, rounds=2, max_tokens=1536):
    recs = [new_record(it, "B2") for it in items]
    convs = [msgs(P.COT.format(problem=P.problem_block(it))) for it in items]
    outs = llm.chat(convs, max_tokens=max_tokens)
    for rec, conv, gens in zip(recs, convs, outs):
        account(rec, gens)
        conv.append({"role": "assistant", "content": gens[0].text})
        rec["pred"] = last_boxed(gens[0].text)
        rec["trace"].append(gens[0].text)
    active = list(range(len(items)))
    for _ in range(rounds):
        fb = llm.chat([convs[i] + [{"role": "user", "content": P.REFINE_FEEDBACK}]
                       for i in active], max_tokens=768)
        still = []
        for i, gens in zip(active, fb):
            account(recs[i], gens)
            recs[i]["trace"].append(gens[0].text)
            if "NO ERRORS" in gens[0].text.upper():
                continue
            convs[i] += [{"role": "user", "content": P.REFINE_FEEDBACK},
                         {"role": "assistant", "content": gens[0].text}]
            still.append(i)
        rw = llm.chat([convs[i] + [{"role": "user", "content": P.REFINE_REWRITE}]
                       for i in still], max_tokens=max_tokens)
        for i, gens in zip(still, rw):
            account(recs[i], gens)
            convs[i] += [{"role": "user", "content": P.REFINE_REWRITE},
                         {"role": "assistant", "content": gens[0].text}]
            recs[i]["trace"].append(gens[0].text)
            recs[i]["pred"] = last_boxed(gens[0].text) or recs[i]["pred"]
        active = still
        if not active:
            break
    return recs


# ---------------------------------------------------------------- B3, B4
def _run_pot(text):
    code = code_block(text, "python", PRINTS)
    if code is None:
        return None, None, "no python block"
    res = run_python(code)
    return code, (last_number_in(res["stdout"]) if res["ok"] else None), res


def program_of_thoughts(items, llm, max_tokens=1536):
    recs = [new_record(it, "B3") for it in items]
    outs = llm.chat([msgs(P.POT.format(problem=P.problem_block(it))) for it in items],
                    max_tokens=max_tokens)
    runs = parallel(_run_pot, [(gens[0].text,) for gens in outs])
    for rec, gens, (code, value, res) in zip(recs, outs, runs):
        account(rec, gens)
        rec["pred"] = fmt(value)
        rec["trace"].append({"text": gens[0].text, "run": res})
    return recs


def pot_verify(items, llm, max_tokens=1536):
    """B4: PoT, an independent re-derivation, and a comparison call if they disagree."""
    recs = program_of_thoughts(items, llm, max_tokens)
    for r in recs:
        r["method"] = "B4"
    outs = llm.chat([msgs(P.POT_REDERIVE.format(problem=P.problem_block(it))) for it in items],
                    temperature=0.7, max_tokens=max_tokens)
    disagree = []
    runs = parallel(_run_pot, [(gens[0].text,) for gens in outs])
    for idx, (rec, gens, (code_b, value_b, res_b)) in enumerate(zip(recs, outs, runs)):
        account(rec, gens)
        rec["trace"].append({"text": gens[0].text, "run": res_b})
        value_a = parse_number(rec["pred"])
        if value_a is None:
            rec["pred"] = fmt(value_b)
        elif value_b is not None and not numbers_match(value_b, value_a):
            code_a = code_block(rec["trace"][0]["text"], "python", PRINTS)
            disagree.append((idx, code_a, value_a, code_b, value_b))
    prompts = [msgs(P.POT_COMPARE.format(problem=P.problem_block(items[i]), code_a=ca,
                                         out_a=va, code_b=cb, out_b=vb))
               for i, ca, va, cb, vb in disagree]
    outs = llm.chat(prompts, max_tokens=max_tokens)
    runs = parallel(_run_pot, [(gens[0].text,) for gens in outs])
    for (i, *_), gens, (_, value_c, res_c) in zip(disagree, outs, runs):
        account(recs[i], gens)
        recs[i]["trace"].append({"text": gens[0].text, "run": res_c})
        if value_c is not None:
            recs[i]["pred"] = fmt(value_c)
        recs[i]["disagreed"] = True
    return recs


# ---------------------------------------------------------------- P: the agent
def _number(x) -> float:
    """A plan value as a float; also accepts arithmetic such as 4*pi*10**-7."""
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return float(x)
    text = str(x).strip()
    text = re.sub(r"\b(sp|sympy|math|np|numpy)\.", "", text)       # sp.pi -> pi
    for a, b in (("×", "*"), ("·", "*"), ("^", "**"), ("π", "pi"), ("−", "-")):
        text = text.replace(a, b)
    v = complex(sympy.sympify(text, locals={"pi": sympy.pi, "e": sympy.E}).evalf())
    if abs(v.imag) > 1e-12:
        raise ValueError("complex value")
    return v.real


def parse_plan(text: str) -> dict:
    """Read the JSON plan, tolerating the slips a small model often makes:
    arithmetic as values (2*10**3), comments, trailing commas."""
    raw = code_block(text, "json")
    if raw is None:
        m = re.search(r"\{.*\}", text, re.DOTALL)
        raw = m.group(0) if m else None
    if raw is None:
        raise ValueError("no JSON plan found")
    raw = re.sub(r"(?m)\s+//.*$", "", raw)            # // comments
    raw = re.sub(r'\\(?![\\"/bfnrtu])', r"\\\\", raw)  # LaTeX such as \Delta in strings
    raw = re.sub(r",\s*([}\]])", r"\1", raw)         # trailing commas

    def evaluate(m):
        expr = m.group(2).strip()
        try:
            json.loads(expr)
            return m.group(0)                        # already valid JSON
        except ValueError:
            pass
        try:
            return m.group(1) + repr(_number(expr))
        except Exception:
            return m.group(1) + json.dumps(expr)     # keep as a string; reported later
    raw = re.sub(r'("value"\s*:\s*)([^"\s\[{][^,\n}]*)', evaluate, raw)
    plan = json.loads(raw)
    for key in ("knowns", "constants", "limits"):
        if not isinstance(plan.get(key), list):
            plan[key] = []
    return plan


def run_checks(payload: dict, timeout: float = 45.0) -> dict:
    """Call physcheck.check_cli in a separate process (see that file)."""
    try:
        proc = subprocess.run([sys.executable, "-m", "physcheck.check_cli"],
                              input=json.dumps(payload), capture_output=True, text=True,
                              timeout=timeout, cwd=REPO_ROOT)
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception as exc:
        failed = {"passed": False, "messages": [f"check could not run: {exc}"], "error": True}
        return {"value": None, "errors": [f"tools failed: {exc}"],
                "dim": dict(failed, tool="dimension_check"),
                "lim": dict(failed, tool="limit_check")}


def plan_quantities(plan: dict) -> tuple[dict, dict, list]:
    """SI values and units of the plan's knowns and constants, plus problems to report.
    An entry without a value (an unknown listed by mistake) is skipped."""
    values, units, errors = {}, {}, []
    for q in plan["constants"] + plan["knowns"]:
        if not isinstance(q, dict) or "symbol" not in q or "value" not in q:
            continue
        name = str(q["symbol"]).strip()
        try:
            number = _number(q["value"])
        except Exception:
            errors.append(f"the value of {name} must be a number given in the problem or a known "
                          f"constant, not {q['value']!r}; derive other quantities in the program")
            continue
        try:
            values[name] = to_si(number, q.get("unit"))
            units[name] = str(q.get("unit") or "1")
        except Exception as exc:
            errors.append(f"the unit of {name} ({q.get('unit')!r}) is not readable: {exc}")
    return values, units, errors


def evaluate_attempt(text: str, item: dict, use_dim: bool, use_lim: bool) -> dict:
    """Run the agent's code and the checks on one reply.

    Returns {"value", "expr", "errors": [...], "dim": report, "lim": report, "passed", ...}.
    `errors` are execution problems (no plan, code crashed, leftover symbols).
    Both checks always run (for the analysis); only the enabled ones decide `passed`.
    """
    out = {"value": None, "expr": None, "errors": [], "dim": None, "lim": None,
           "passed": False, "plain": False, "filled": [], "boxed": None,
           "formula_value": None, "agree": None}
    # the answer of the step-by-step solution (part 1)
    out["boxed"] = parse_number(last_boxed(text))
    out["value"] = out["boxed"]
    try:
        plan = parse_plan(text)
    except Exception as exc:
        out["errors"].append(f"could not read the JSON plan: {exc}")
        return out
    values, units, problems = plan_quantities(plan)
    out["errors"] += problems
    target = plan.get("target") if isinstance(plan.get("target"), dict) else {}
    target_unit = clean_unit(item.get("unit")) or clean_unit(target.get("unit")) or "1"
    code = code_block(text, "python", DEFINES_ANSWER)
    if code is None:
        out["errors"].append("no ```python block found")
        return out
    degrees = ("deg", "degree", "degrees")
    prologue = agent_prologue(values,
                              angle_inputs=any(clean_unit(u) in degrees for u in units.values()),
                              angle_target=target_unit in degrees)
    run = run_python(code, epilogue=AGENT_EPILOGUE, prologue=prologue)
    result = extract_agent_expr(run["stdout"]) if run["ok"] else None
    if result is None:
        out["errors"].append("the program failed: " + (run["stderr"].strip()[-600:] or "no output"))
        return out
    out["expr"] = result["expr"]
    out["plain"] = result.get("free_symbols") == []
    # well-known constants the result uses without declaring them (g, G, k_B, ...)
    for name in result.get("free_symbols", []):
        if name not in values and name in WELL_KNOWN:
            value, unit = WELL_KNOWN[name]
            values[name], units[name] = to_si(value, unit), unit
            out["filled"].append(name)
    res = run_checks({"expr": result["expr"], "srepr": result["srepr"],
                      "values": values, "units": units,
                      "target_unit": target_unit, "limits": plan["limits"],
                      "screen_limits": use_dim})
    out["formula_value"], out["dim"], out["lim"] = res["value"], res["dim"], res["lim"]
    out["errors"] += res["errors"]
    if out["boxed"] is None:
        out["value"] = out["formula_value"]  # no boxed answer: the formula's number
    elif out["formula_value"] is not None:
        out["agree"] = numbers_match(out["formula_value"], out["boxed"])
    ok = not out["errors"] and out["value"] is not None and out["agree"] is True
    if use_dim:
        ok = ok and out["dim"]["passed"]
    if use_lim:
        ok = ok and out["lim"]["passed"]
    out["passed"] = ok
    return out


def target_unit_hint(item: dict) -> str:
    """What the plan prompt shows for the target unit."""
    unit = clean_unit(item.get("unit"))
    return f'"{unit}"' if unit else "the unit of the answer, as a string"


def _report(att: dict, use_dim: bool, use_lim: bool) -> str:
    lines = [f"- {e}" for e in att["errors"]]
    if att.get("boxed") is None:
        lines.append("- no boxed final answer was found in part 1")
    if att.get("agree") is False:
        lines.append(f"- your formula gives {att['formula_value']:.6g} but your boxed answer is "
                     f"{att['boxed']:.6g}: at least one of them is wrong")
    if att.get("plain"):
        lines.append("- your answer is a plain number, so its units and limits cannot be "
                     "checked: answer() must return a formula in its parameters, with no values")
    if use_dim and att["dim"] and not att["dim"]["passed"]:
        lines += [f"- dimension check: {m}" for m in att["dim"]["messages"]]
    if use_lim and att["lim"] and not att["lim"]["passed"]:
        lines += [f"- limit check: {m}" for m in att["lim"]["messages"]]
    return "\n".join(lines) or "- unknown problem"


def _rank(att: dict, use_dim: bool, use_lim: bool) -> tuple:
    """How strongly the tools vouch for an attempt's answer (higher is better).
    A check speaks for the answer only if the formula reproduces the boxed number."""
    if att["value"] is None:
        return (0, 0, 0, 0)
    agree = att.get("agree") is True
    dim_ok = agree and (not use_dim or bool(att["dim"] and att["dim"]["passed"]))
    lim_ok = agree and (not use_lim or bool(att["lim"] and att["lim"]["passed"]))
    return (1, int(dim_ok), int(lim_ok), int(agree))


def agent(items, llm, use_dim=True, use_lim=True, max_revisions=2, max_tokens=3072,
          first_attempts=None):
    """P (both checks), P-D (dimension only), P-L (limits only), P-0 (no checks).

    first_attempts: {problem id: {"text", "prompt_tokens", "completion_tokens"}}, the first
    replies of another agent condition. All conditions send the same first prompt, so the
    ablations reuse P's first reply (and count its tokens): they then differ only in which
    checks trigger a revision and choose the answer.
    """
    name = {(True, True): "P", (True, False): "P-D", (False, True): "P-L",
            (False, False): "P-0"}[(use_dim, use_lim)]
    recs = [new_record(it, name) for it in items]
    convs = [msgs(P.AGENT.format(problem=P.problem_block(it), unit=target_unit_hint(it)))
             for it in items]
    active = list(range(len(items)))
    best = [None] * len(items)
    for attempt in range(max_revisions + 1):
        reused = {i: (first_attempts or {}).get(items[i]["id"]) for i in active} if attempt == 0 else {}
        reused = {i: c for i, c in reused.items() if c}
        to_generate = [i for i in active if i not in reused]
        generated = llm.chat([convs[i] for i in to_generate], max_tokens=max_tokens) if to_generate else []
        by_index = dict(zip(to_generate, generated))
        for i, c in reused.items():
            by_index[i] = [Generation(c["text"], c.get("prompt_tokens", 0), c.get("completion_tokens", 0))]
        outs = [by_index[i] for i in active]
        attempts = parallel(evaluate_attempt, [(gens[0].text, items[i], use_dim, use_lim)
                                               for i, gens in zip(active, outs)])
        still = []
        for i, gens, att in zip(active, outs, attempts):
            rec, text = recs[i], gens[0].text
            account(rec, gens)
            rec["trace"].append({"attempt": attempt, "text": text, "reused": i in reused,
                                 "prompt_tokens": gens[0].prompt_tokens,
                                 "completion_tokens": gens[0].completion_tokens, **att})
            # The answer changes only when the tools vouch for a later attempt more
            # strongly than for the one kept so far (ties keep the earlier answer).
            rank = _rank(att, use_dim, use_lim)
            if attempt == 0 or rank > best[i]:
                best[i] = rank
                rec["pred"] = fmt(att["value"])
                rec["chosen_attempt"] = attempt
                rec["flagged"] = not att["passed"]  # answered, but the checks failed
            if attempt == 0:
                rec["first_pred"] = fmt(att["value"])
            if att["passed"]:
                continue
            if attempt < max_revisions:
                convs[i] = convs[i] + [
                    {"role": "assistant", "content": text},
                    {"role": "user", "content": P.AGENT_REVISE.format(
                        report=_report(att, use_dim, use_lim))}]
                still.append(i)
        active = still
        if not active:
            break
    return recs


METHODS = {
    "B0": chain_of_thought,
    "B1": self_consistency,
    "B2": self_refine,
    "B3": program_of_thoughts,
    "B4": pot_verify,
    "P": lambda items, llm, **kw: agent(items, llm, True, True, **kw),
    "P-D": lambda items, llm, **kw: agent(items, llm, True, False, **kw),
    "P-L": lambda items, llm, **kw: agent(items, llm, False, True, **kw),
    "P-0": lambda items, llm, **kw: agent(items, llm, False, False, **kw),
}


def run_method(name: str, items, llm, **kwargs):
    t0 = time.time()
    recs = METHODS[name](items, llm, **kwargs)
    wall = time.time() - t0
    for r in recs:
        r["wall_seconds"] = wall / max(1, len(recs))
    return recs
