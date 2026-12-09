"""Tool 1: the dimension check.

Input: a symbolic result (string, SymPy syntax), the unit of every symbol,
and the unit the answer should have.
The check walks the expression tree and enforces three rules:
  1. every term of a sum has the same dimension (homogeneity);
  2. arguments of sin, cos, exp, log, ... are dimensionless;
  3. the result has the dimension of the target unit.
It returns a report the agent can read; it never sees the gold answer.
"""
from __future__ import annotations

from fractions import Fraction

import sympy as sp

from .units import dim_mul, dim_pow, dim_str, parse_dimension


class DimError(Exception):
    pass


def _dim_of(expr: sp.Expr, sym_dims: dict, problems: list) -> dict:
    """Return the dimension of expr; append rule violations to `problems`."""
    if expr.is_Number or expr in (sp.pi, sp.E, sp.I):
        return {}
    if expr.is_Symbol:
        name = str(expr)
        if name not in sym_dims:
            raise DimError(f"no unit declared for symbol '{name}'")
        return sym_dims[name]
    if isinstance(expr, sp.Add):
        dims = [(_dim_of(t, sym_dims, problems), t) for t in expr.args]
        first, first_term = dims[0]
        for d, t in dims[1:]:
            if d != first:
                problems.append(
                    f"sum is not homogeneous: '{first_term}' has [{dim_str(first)}] "
                    f"but '{t}' has [{dim_str(d)}]")
        return first
    if isinstance(expr, sp.Mul):
        out: dict = {}
        for a in expr.args:
            out = dim_mul(out, _dim_of(a, sym_dims, problems))
        return out
    if isinstance(expr, sp.Pow):
        base, exp = expr.args
        base_dim = _dim_of(base, sym_dims, problems)
        exp_dim = _dim_of(exp, sym_dims, problems)
        if exp_dim:
            problems.append(f"exponent '{exp}' is not dimensionless [{dim_str(exp_dim)}]")
        if not base_dim:
            return {}
        if exp.is_Rational:
            return dim_pow(base_dim, Fraction(int(exp.p), int(exp.q)))
        if exp.is_Number:
            return dim_pow(base_dim, Fraction(float(exp)).limit_denominator(12))
        problems.append(f"dimensional base '{base}' raised to a symbolic power '{exp}'")
        return {}
    if isinstance(expr, (sp.Abs, sp.re, sp.im, sp.sign)) and len(expr.args) == 1:
        d = _dim_of(expr.args[0], sym_dims, problems)
        return {} if isinstance(expr, sp.sign) else d
    if isinstance(expr, (sp.Max, sp.Min)):
        dims = [_dim_of(a, sym_dims, problems) for a in expr.args]
        if any(d != dims[0] for d in dims):
            problems.append(f"Max/Min of quantities with different dimensions: '{expr}'")
        return dims[0]
    if isinstance(expr, sp.Function):  # sin, cos, exp, log, atan, ...
        for a in expr.args:
            d = _dim_of(a, sym_dims, problems)
            if d:
                problems.append(
                    f"argument of {expr.func.__name__}() must be dimensionless, "
                    f"but '{a}' has [{dim_str(d)}]")
        return {}
    raise DimError(f"cannot analyse expression of type {type(expr).__name__}: '{expr}'")


def check_dimensions(expr, symbol_units: dict[str, str], target_unit: str | None) -> dict:
    """Run the dimension check.

    expr          SymPy expression or string, e.g. "sqrt(2*g*h)"
    symbol_units  {"g": "m/s^2", "h": "m"}
    target_unit   unit the answer must have, e.g. "m/s"
    Returns {"passed": bool, "messages": [...], "result_dim": str, "target_dim": str}
    """
    report = {"tool": "dimension_check", "passed": False, "messages": [],
              "result_dim": None, "target_dim": None}
    try:
        sym_dims = {name: parse_dimension(u) for name, u in symbol_units.items()}
        target = parse_dimension(target_unit)
        report["target_dim"] = dim_str(target)
        if isinstance(expr, str):
            expr = sp.sympify(expr, locals={n: sp.Symbol(n) for n in symbol_units})
        problems: list[str] = []
        result = _dim_of(expr, sym_dims, problems)
        report["result_dim"] = dim_str(result)
        if result != target:
            problems.append(f"result has [{dim_str(result)}] but the target unit "
                            f"'{target_unit}' needs [{dim_str(target)}]")
        report["messages"] = problems
        report["passed"] = not problems
    except Exception as exc:  # unparsable unit, unknown symbol, ...
        report["messages"] = [f"check could not run: {exc}"]
        report["error"] = True
    return report


def screen_limit_cases(cases: list, symbol_units: dict[str, str],
                       target_unit: str | None) -> tuple[list, list]:
    """Split limiting cases into usable ones and ones whose expected value cannot be
    right on dimensional grounds (units used to check the limit tool's input).

    A case is set aside when its expected value is a nonzero expression whose dimension
    differs from the target's, or uses a symbol that has no unit in the plan. Such a case
    says nothing about the result, so the limit check does not count it.
    """
    try:
        target = parse_dimension(target_unit)
    except Exception:
        return list(cases or []), []
    keep, skipped = [], []
    for case in cases or []:
        if not isinstance(case, dict):
            continue
        text = str(case.get("expected", "")).strip()
        if text in ("0", "0.0", "oo", "-oo", "inf", "-inf", "infinity", "-infinity", "+oo"):
            keep.append(case)
            continue
        try:
            expr = sp.sympify(text, locals={n: sp.Symbol(n) for n in symbol_units})
            unknown = sorted(str(x) for x in expr.free_symbols if str(x) not in symbol_units)
            if unknown:
                skipped.append({"case": case, "reason": f"uses symbols without a unit: {unknown}"})
                continue
            dims = {n: parse_dimension(symbol_units[str(x)])
                    for x in expr.free_symbols for n in [str(x)]}
            problems: list[str] = []
            d = _dim_of(expr, dims, problems)
            if problems or d != target:
                skipped.append({"case": case, "reason": f"expected value has [{dim_str(d)}], "
                                f"the result needs [{dim_str(target)}]"})
                continue
        except Exception as exc:  # unreadable expectation: let the limit check report it
            keep.append(case)
            continue
        keep.append(case)
    return keep, skipped
