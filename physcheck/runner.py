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


def run_python(code: str, timeout: float = 20.0, epilogue: str = "") -> dict:
    """Run code; return {"ok", "stdout", "stderr", "timeout"}."""
    program = PRELUDE + "\n" + code + "\n" + epilogue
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


# Epilogue for the agent: print the symbolic result in a form we can parse back.
AGENT_EPILOGUE = """
import json as _json
try:
    _r = answer_expr
except NameError:
    raise SystemExit("ERROR: your code must define a variable named answer_expr")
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
