"""Tool 0: a time-limited, offline Python runner.

Model-written code runs in a separate `python -I` process with a timeout.
A small prelude disables network sockets, so the code cannot fetch answers.
The same runner is used by the program-of-thoughts baselines and the agent.
"""
from __future__ import annotations

import json
import multiprocessing as mp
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
print("__ANSWER_EXPR__" + _json.dumps(str(sp.sympify(_r))))
"""


def extract_agent_expr(stdout: str) -> str | None:
    for line in reversed(stdout.splitlines()):
        if line.startswith("__ANSWER_EXPR__"):
            return json.loads(line[len("__ANSWER_EXPR__"):])
    return None


def _target(q, fn, args):
    try:
        q.put(("ok", fn(*args)))
    except Exception as exc:  # pragma: no cover
        q.put(("err", str(exc)))


def call_with_timeout(fn, args: tuple, timeout: float = 20.0, default=None):
    """Run fn(*args) in a child process (SymPy limits can hang)."""
    ctx = mp.get_context("fork")
    q = ctx.Queue()
    p = ctx.Process(target=_target, args=(q, fn, args))
    p.start()
    try:
        status, value = q.get(timeout=timeout)
    except Exception:  # timed out (or child crashed)
        status, value = "err", None
    if p.is_alive():
        p.kill()
    p.join()
    return value if status == "ok" else default
