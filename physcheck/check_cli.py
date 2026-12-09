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

from .dimensions import check_dimensions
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
        expr = sp.sympify(p["expr"], locals={n: sp.Symbol(n) for n in units})
    except Exception as exc:
        out["errors"].append(f"could not parse the result: {exc}")
        return out

    # 1) number: substitute the SI values, convert to the requested unit
    leftover = sorted(str(s) for s in expr.free_symbols if str(s) not in values)
    if leftover:
        out["errors"].append(f"result contains symbols without a value in the plan: {leftover}")
    else:
        try:
            with time_limit(10):
                si = complex(expr.subs({sp.Symbol(n): v for n, v in values.items()}).evalf())
            if abs(si.imag) > 1e-9 * max(1.0, abs(si.real)):
                out["errors"].append(f"result is complex: {si}")
            elif si.real != si.real or abs(si.real) == float("inf"):
                out["errors"].append("result is not a finite number")
            else:
                try:
                    out["value"] = from_si(si.real, p["target_unit"])
                except Exception:
                    out["value"] = si.real  # unit not machine-readable: keep SI
        except Exception as exc:
            out["errors"].append(f"could not evaluate the result: {exc}")

    # 2) dimension check (only symbols that appear in the result matter)
    used = {n: u for n, u in units.items() if sp.Symbol(n) in expr.free_symbols}
    try:
        with time_limit(10):
            out["dim"] = check_dimensions(p["expr"], used, p["target_unit"])
    except TimeoutError as exc:
        out["dim"] = {"tool": "dimension_check", "passed": False, "messages": [str(exc)],
                      "error": True}

    # 3) limit check
    try:
        with time_limit(25):
            out["lim"] = check_limits(p["expr"], p["limits"], list(units))
    except TimeoutError as exc:
        out["lim"] = {"tool": "limit_check", "passed": False, "messages": [str(exc)],
                      "error": True}
    return out


if __name__ == "__main__":
    print(json.dumps(evaluate(json.load(sys.stdin)), default=str))
