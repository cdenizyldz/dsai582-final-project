"""Tool 0: a time-limited, offline Python runner.

Model-written code runs in a separate `python -I` process with a timeout.
A small prelude disables network sockets, so the code cannot fetch answers.
The same runner is used by the program-of-thoughts baselines and the agent.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile

PRELUDE = """
import socket as _s
def _blocked(*a, **k):
    raise RuntimeError("network access is disabled in this sandbox")
_s.socket = _blocked
_s.create_connection = _blocked
import math
import sympy as sp
from sympy import *
"""


def run_python(code: str, timeout: float = 20.0, epilogue: str = "", prologue: str = "") -> dict:
    """Run code (after the prelude and an optional prologue, before an optional
    epilogue); return {"ok", "stdout", "stderr", "timeout"}."""
    program = PRELUDE + "\n" + prologue + "\n" + code + "\n" + epilogue
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(program)
        path = f.name
    try:
        proc = subprocess.run([sys.executable, "-I", path], capture_output=True,
                              text=True, timeout=timeout)
        return {"ok": proc.returncode == 0, "stdout": proc.stdout[-4000:],
                "stderr": proc.stderr[-2000:], "timeout": False}
    except subprocess.TimeoutExpired:
        return {"ok": False, "stdout": "", "stderr": f"timed out after {timeout}s",
                "timeout": True}


# Prologue for the agent: every symbol of the plan exists as a SymPy symbol
# (positive if its value is positive), so code that forgets to declare one still runs.
def agent_prologue(values: dict, angle_inputs: bool = False, angle_target: bool = False) -> str:
    """angle_inputs: the plan gives some angle in degrees; angle_target: the answer is wanted
    in degrees. The tools already convert both, so the program's own conversions
    (sp.rad, sp.deg, math.radians, math.degrees) are made no-ops to avoid doing it twice."""
    lines = ["_PLAN_SYMBOLS = {}"]
    if angle_inputs:
        lines.append("sp.rad = rad = math.radians = lambda x: x")
    if angle_target:
        lines.append("sp.deg = deg = math.degrees = lambda x: x")
    for name, value in values.items():
        if not name.isidentifier():
            continue
        kind = "positive=True" if value > 0 else ("negative=True" if value < 0 else "real=True")
        target = f"_PLAN_SYMBOLS[{name!r}]" if name in PROTECTED else f"{name} = _PLAN_SYMBOLS[{name!r}]"
        lines.append(f"{target} = sp.Symbol({name!r}, {kind})")
    return "\n".join(lines)


# names the prologue never overwrites (SymPy and Python names the model's code may need)
PROTECTED = {"sp", "math", "N", "S", "E", "I", "O", "Q", "pi", "oo", "print", "sqrt", "exp",
             "log", "sin", "cos", "tan", "Symbol", "symbols", "answer", "answer_expr",
             "lambda", "beta", "gamma", "zeta", "re", "im", "Abs", "diff", "solve", "limit"}

# Epilogue for the agent: get the symbolic result and print it in a form we can
# parse back. The result is the function answer(...) called with the plan's
# symbols (preferred), or a variable answer_expr.
AGENT_EPILOGUE = """
import json as _json, inspect as _inspect
_plan = globals().get("_PLAN_SYMBOLS", {})
if _inspect.isfunction(globals().get("answer")):
    _args = []
    for _p in _inspect.signature(answer).parameters.values():
        if _p.kind in (_p.VAR_POSITIONAL, _p.VAR_KEYWORD):
            continue
        _args.append(_plan.get(_p.name, sp.Symbol(_p.name, positive=True)))
    _r = answer(*_args)
elif "answer_expr" in globals():
    _r = answer_expr
else:
    raise SystemExit("ERROR: your code must define a function answer(...) whose parameters "
                     "are plan symbols")
_r = sp.sympify(_r)
print("__ANSWER_EXPR__" + _json.dumps({"expr": str(_r), "srepr": sp.srepr(_r),
                                       "free_symbols": sorted(str(s) for s in _r.free_symbols)}))
"""


def extract_agent_expr(stdout: str) -> dict | None:
    """{"expr": readable string, "srepr": exact SymPy form} printed by AGENT_EPILOGUE."""
    for line in reversed(stdout.splitlines()):
        if line.startswith("__ANSWER_EXPR__"):
            return json.loads(line[len("__ANSWER_EXPR__"):])
    return None
