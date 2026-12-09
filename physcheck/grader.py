"""Rule-based grader (outside the agent loop; only the grader sees gold answers).

Numerical answers (UGPhysics type NV): correct if within 1 % relative error.
Expression answers (type EX): correct if equal at random points (SymPy).
"""
from __future__ import annotations

import math
import random
import re

import sympy as sp
from sympy.parsing.sympy_parser import (implicit_multiplication,
                                        parse_expr, standard_transformations)

_TRANSFORMS = standard_transformations + (implicit_multiplication,)

REL_TOL = 0.01


def last_boxed(text: str) -> str | None:
    """Content of the last \\boxed{...} in text (handles nested braces)."""
    if not text:
        return None
    idx = text.rfind("\\boxed")
    if idx < 0:
        return None
    i = text.find("{", idx)
    if i < 0:
        return None
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j].strip()
    return None


def _latex_to_plain(s: str) -> str:
    s = s.strip().strip("$").strip()
    s = re.sub(r"\\(text|mathrm|operatorname)\{[^}]*\}", "", s)  # drop units written as text
    s = s.replace("\\left", "").replace("\\right", "").replace("\\!", "").replace("\\,", "")
    s = s.replace("−", "-").replace("\\approx", "=").replace("~", "")
    s = re.sub(r"\^\s*\{?\s*\\circ\s*\}?", "", s).replace("°", "")  # 30^\circ -> 30
    s = s.replace("\\%", "").replace("%", "")
    if "=" in s:  # "v = 3.2" -> "3.2"
        s = s.split("=")[-1]
    s = re.sub(r"(\d),(\d{3})", r"\1\2", s)  # 1,000 -> 1000
    s = re.sub(r"\s*\\(times|cdot)\s*10\s*\^\s*\{?\s*([+-]?\d+)\s*\}?", r"e\2", s)
    s = re.sub(r"\s*[x×]\s*10\s*\^\s*\{?\s*([+-]?\d+)\s*\}?", r"e\1", s)
    s = re.sub(r"\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}", r"((\1)/(\2))", s)
    s = re.sub(r"\\sqrt\{([^{}]*)\}", r"sqrt(\1)", s)
    s = s.replace("\\pi", "pi").replace("^", "**").replace("{", "(").replace("}", ")")
    s = s.replace("\\times", "*").replace("\\cdot", "*")
    return s.strip()


def parse_number(s: str | None, allow_unit: bool = True) -> float | None:
    """'3.2 \\times 10^{4}' -> 32000.0 ; returns None if not a number.

    With allow_unit, a trailing unit ("12.5 m/s") is ignored; gold answers are
    parsed without it, so that a formula such as "2 g h" is not read as 2.
    """
    if s is None:
        return None
    plain = _latex_to_plain(str(s))
    try:
        return float(plain)
    except ValueError:
        pass
    try:  # arithmetic such as 2/3 or sqrt(2)*pi
        v = complex(sp.sympify(plain).evalf())
        if not (math.isfinite(v.real) and abs(v.imag) < 1e-12):
            return None
        return v.real
    except Exception:
        pass
    try:  # implicit products such as 5sqrt(2) or 3pi
        v = complex(parse_expr(plain, transformations=_TRANSFORMS).evalf())
        if math.isfinite(v.real) and abs(v.imag) < 1e-12:
            return v.real
    except Exception:
        pass
    if not allow_unit:
        return None
    # a number followed by a unit, e.g. "3.2 m/s" or "4.5e3 J" (not "5 sqrt(2)")
    m = re.match(r"\s*([+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?)\s*"
                 r"(?!sqrt|pi|exp|log|ln|sin|cos|tan|\()[a-zA-Z°%]", plain)
    return float(m.group(1)) if m else None


def numbers_match(pred: float | None, gold: float | None, rel_tol: float = REL_TOL) -> bool:
    if pred is None or gold is None or not math.isfinite(pred):
        return False
    if gold == 0:
        return abs(pred) < 1e-9
    return abs(pred - gold) <= rel_tol * abs(gold)


def _to_expr(s: str) -> sp.Expr:
    plain = _latex_to_plain(s)
    plain = re.sub(r"_\(?(\w+)\)?", r"_\1", plain)  # m_(1) -> m_1
    plain = plain.replace("\\", "")
    return parse_expr(plain, transformations=_TRANSFORMS)


def expressions_match(pred: str, gold: str, trials: int = 6) -> bool:
    try:
        a, b = _to_expr(pred), _to_expr(gold)
    except Exception:
        return False
    norm = lambda s: str(s).replace("_", "").lower()  # m_1 == m1
    a = a.subs({s: sp.Symbol(norm(s)) for s in a.free_symbols})
    b = b.subs({s: sp.Symbol(norm(s)) for s in b.free_symbols})
    if {str(s) for s in a.free_symbols} != {str(s) for s in b.free_symbols}:
        return False
    rng = random.Random(1)
    for _ in range(trials):
        point = {s: rng.uniform(0.5, 2.5) for s in a.free_symbols}
        point_b = {s: point[sp.Symbol(str(s))] if sp.Symbol(str(s)) in point else 1.0
                   for s in b.free_symbols}
        try:
            va, vb = complex(a.evalf(subs=point)), complex(b.evalf(subs=point_b))
        except Exception:
            return False
        if abs(va - vb) > 1e-6 * max(1.0, abs(vb)):
            return False
    return True


def grade(pred_text: str | None, gold_text: str, answer_type: str) -> bool:
    """pred_text is the model's final answer string (already extracted)."""
    if pred_text is None:
        return False
    gold = last_boxed(gold_text) or gold_text
    if answer_type == "NV":
        return numbers_match(parse_number(pred_text), parse_number(gold, allow_unit=False))
    return expressions_match(pred_text, gold)
