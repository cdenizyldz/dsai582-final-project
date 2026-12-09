"""Tool 2: the limiting-case check.

The agent proposes up to three limiting cases, each as
    {"symbol": "m2", "to": "0", "expected": "g", "why": "..."}
meaning: "when m2 -> 0 the result should become g".
SymPy computes the limit of the agent's result and compares it with the
expected expression. A case passes if the two are equal (symbolically, or
numerically at random positive points when simplify cannot decide).
"""
from __future__ import annotations

import random

import sympy as sp

MAX_CASES = 3


def _parse(text, symbols: dict) -> sp.Expr:
    text = str(text).strip()
    if text in ("oo", "inf", "infinity", "+oo"):
        return sp.oo
    if text in ("-oo", "-inf", "-infinity"):
        return -sp.oo
    return sp.sympify(text, locals=symbols)


def equal(a: sp.Expr, b: sp.Expr, symbols: list, trials: int = 5, rtol: float = 1e-6) -> bool:
    """Are two expressions equal? Symbolic first, then random positive points."""
    if a == b:
        return True
    if a.has(sp.oo, -sp.oo, sp.zoo, sp.nan) or b.has(sp.oo, -sp.oo, sp.zoo, sp.nan):
        return sp.simplify(a) == sp.simplify(b)  # infinities: exact match only
    try:
        if sp.simplify(a - b) == 0:
            return True
    except Exception:
        pass
    free = sorted((a.free_symbols | b.free_symbols), key=str)
    rng = random.Random(0)
    for _ in range(trials):
        point = {s: rng.uniform(0.5, 3.0) for s in free}
        try:
            va, vb = complex(a.evalf(subs=point)), complex(b.evalf(subs=point))
        except Exception:
            return False
        if abs(va - vb) > rtol * max(1.0, abs(va), abs(vb)):
            return False
    return True


def check_limits(expr, cases: list[dict], symbol_names: list[str]) -> dict:
    """Evaluate the agent's limiting cases on its own result."""
    report = {"tool": "limit_check", "passed": False, "messages": [], "cases": []}
    symbols = {n: sp.Symbol(n, positive=True) for n in symbol_names}
    try:
        if isinstance(expr, str):
            expr = sp.sympify(expr, locals=symbols)
        else:  # same names, but positive=True everywhere, so limits are well defined
            expr = expr.xreplace({s: symbols[s.name] for s in expr.free_symbols
                                  if s.name in symbols})
    except Exception as exc:
        report["messages"] = [f"check could not run: cannot parse result ({exc})"]
        report["error"] = True
        return report
    usable = [c for c in (cases or []) if isinstance(c, dict)][:MAX_CASES]
    if not usable:
        report["messages"] = ["no limiting cases were proposed"]
        report["error"] = True
        return report
    all_ok = True
    for case in usable:
        entry = {"case": case, "passed": False}
        try:
            sym = symbols.get(str(case["symbol"]))
            if sym is None:
                raise ValueError(f"unknown symbol '{case['symbol']}'")
            target = _parse(case.get("to", "0"), symbols)
            expected = _parse(case["expected"], symbols)
            got = sp.limit(expr, sym, target)
            entry["got"] = str(got)
            entry["passed"] = bool(equal(sp.simplify(got), expected, list(symbols.values())))
            if not entry["passed"]:
                report["messages"].append(
                    f"limit {case['symbol']} -> {case.get('to', '0')}: your result gives "
                    f"{got}, but you expected {case['expected']}")
        except Exception as exc:
            entry["error"] = str(exc)
            report["messages"].append(f"case {case} could not be evaluated: {exc}")
        all_ok = all_ok and entry["passed"]
        report["cases"].append(entry)
    report["passed"] = all_ok
    return report
