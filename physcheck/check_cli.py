"""Runs the numeric evaluation and both physics checks in a separate process.

Usage (done for you by methods.run_checks):
    echo '{"expr": "...", "values": {...}, "units": {...},
           "target_unit": "m/s", "limits": [...]}' | python -m physcheck.check_cli
A separate process means a SymPy computation that hangs can be killed, and
each part also has its own time limit so one slow limit cannot hide the
result of the dimension check.
"""
from __future__ import annotations

import json
import signal
import sys
from contextlib import contextmanager

import sympy as sp

from .dimensions import check_dimensions, screen_limit_cases
from .limits import check_limits
from .units import from_si


@contextmanager
def time_limit(seconds: int):
    def handler(signum, frame):
        raise TimeoutError(f"timed out after {seconds}s")
    old = signal.signal(signal.SIGALRM, handler)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def evaluate(p: dict) -> dict:
    """p: expr, values (SI numbers), units, target_unit, limits."""
    out = {"value": None, "errors": [], "dim": None, "lim": None}
    units, values = p["units"], p["values"]
    try:
        if p.get("srepr"):  # exact form printed by the agent's own program
            expr = sp.sympify(p["srepr"])
        else:
            expr = sp.sympify(p["expr"], locals={n: sp.Symbol(n) for n in units})
    except Exception as exc:
        out["errors"].append(f"could not parse the result: {exc}")
        return out

    # 1) number: substitute the SI values, convert to the requested unit
    leftover = sorted(s.name for s in expr.free_symbols if s.name not in values)
    if leftover:
        out["errors"].append(
            f"the result contains symbols that have no value in the plan: {leftover}; "
            "add them to \"knowns\" or \"constants\" (with value and unit) or eliminate them")
    else:
        try:
            with time_limit(10):
                si = complex(expr.xreplace({s: sp.Float(values[s.name])
                                            for s in expr.free_symbols}).evalf())
            if abs(si.imag) > 1e-9 * max(1.0, abs(si.real)):
                out["errors"].append(f"result is complex: {si}")
            elif si.real != si.real or abs(si.real) == float("inf"):
                out["errors"].append("result is not a finite number")
            elif not expr.free_symbols:
                out["value"] = si.real  # a plain number: taken as given in the target unit
            else:
                try:
                    out["value"] = from_si(si.real, p["target_unit"])
                except Exception:
                    out["value"] = si.real  # unit not machine-readable: keep SI
        except Exception as exc:
            out["errors"].append(f"could not evaluate the result: {exc}")

    # 2) dimension check (only symbols that appear in the result matter)
    names = {s.name for s in expr.free_symbols}
    used = {n: u for n, u in units.items() if n in names}
    try:
        with time_limit(10):
            out["dim"] = check_dimensions(expr, used, p["target_unit"])
    except TimeoutError as exc:
        out["dim"] = {"tool": "dimension_check", "passed": False, "messages": [str(exc)],
                      "error": True}

    # 3) limit check. With the dimension tool on ("screen_limits"), a case whose
    #    expected value has the wrong units is set aside first: it is a mistake in the
    #    expectation, not evidence about the result.
    cases, skipped = p["limits"], []
    if p.get("screen_limits"):
        cases, skipped = screen_limit_cases(cases, units, p["target_unit"])
    try:
        if skipped and not cases:
            out["lim"] = {"tool": "limit_check", "passed": True, "messages": [], "cases": [],
                          "vacuous": True}
        else:
            with time_limit(25):
                out["lim"] = check_limits(expr, cases, sorted(set(units) | names))
    except TimeoutError as exc:
        out["lim"] = {"tool": "limit_check", "passed": False, "messages": [str(exc)],
                      "error": True}
    out["lim"]["skipped"] = skipped
    return out


if __name__ == "__main__":
    print(json.dumps(evaluate(json.load(sys.stdin)), default=str))
