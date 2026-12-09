"""All prompts in one place, so they are easy to read and to quote in the paper."""

SYSTEM = "You are a careful physics problem solver."


def problem_block(item: dict) -> str:
    unit = item.get("unit") or ""
    if unit:
        ask = f"Give the final answer as a number expressed in {unit}."
    else:
        ask = ("Give the final answer as a number in the unit the problem asks for "
               "(SI units if none is stated).")
    return f"Problem:\n{item['problem']}\n\n{ask}"


BOXED_RULE = ("End your answer with the line 'So the final answer is \\boxed{NUMBER}.' "
              "Put only the number inside the box, without units.")

# B0 / B1: chain of thought
COT = "{problem}\n\nSolve the problem step by step. " + BOXED_RULE.replace("{", "{{").replace("}", "}}")

# B2: self-refine (feedback, then refinement)
REFINE_FEEDBACK = (
    "Review the solution above critically. Look for errors in the physical principles, "
    "the setup and signs, the algebra, the arithmetic, the units, and the reading of the "
    "problem. List each concrete error. If you find none, reply exactly: NO ERRORS.")
REFINE_REWRITE = ("Using your review, write a corrected complete solution. " + BOXED_RULE)

# B3 / B4: program of thoughts
POT = (
    "{problem}\n\nWrite a Python program that computes the answer. The math and sympy "
    "modules are available. The program must print ONLY the final numerical answer "
    "(in the requested unit) on its last line. Put the whole program in one ```python block.")
POT_REDERIVE = (
    "{problem}\n\nSolve this problem with an independent derivation: first state which "
    "principle you use and why, preferably a different route than the most obvious one "
    "(for example energy instead of forces). Then write a Python program that computes "
    "the answer and prints ONLY the final number (in the requested unit) on its last "
    "line. Put the whole program in one ```python block.")
POT_COMPARE = (
    "{problem}\n\nTwo programs were written for this problem and gave different results.\n\n"
    "Program A:\n```python\n{code_a}\n```\nOutput A: {out_a}\n\n"
    "Program B:\n```python\n{code_b}\n```\nOutput B: {out_b}\n\n"
    "Find which derivation is wrong and why. Then write one corrected Python program that "
    "prints ONLY the final number (in the requested unit) on its last line, in one ```python block.")

# P: the proposed agent
AGENT = """{problem}

You solve this problem as an agent. After you answer, executable tools check your work:
a dimension checker and a limiting-case checker. Reply in three parts.

1. THINK: in a few sentences, name the principles that apply and derive the result as a
formula in symbols (no numbers yet).

2. PLAN: one ```json block with plain JSON (no comments):
{{
  "knowns": [{{"symbol": "m1", "value": 4.0, "unit": "kg"}}, ...],
  "constants": [{{"symbol": "g", "value": 9.8, "unit": "m/s^2"}}, ...],
  "target": {{"symbol": "a", "unit": {unit}}},
  "principles": ["Newton's second law", ...],
  "limits": [{{"symbol": "m2", "to": "0", "expected": "g", "why": "m1 falls freely"}}, ...]
}}
"knowns" lists every quantity given in the problem with the unit used in the problem;
"constants" lists the physical constants you need. A value is a number such as 0.0012 or
6.0e4, or a short expression in quotes such as "4*pi*1e-7". "limits" gives up to 3 cases you
are sure of, saying what the RESULT must become when a symbol goes to "0", "oo", a number or
another symbol; an expected value has the same units as the result (or is 0 or oo).
Symbols must be valid Python names (m1, v0, theta, k_B).

3. SOLVE: one ```python block that writes the formula with SymPy, like this:
```python
import sympy as sp
m1, m2, g = sp.symbols('m1 m2 g', positive=True)
a = (m1 - m2) * g / (m1 + m2)
answer_expr = a
```
Rules for the program: use only symbols from the plan; never type a value from the problem
into it, never call .subs() with values, and never convert units. The tools insert the values
from your plan, convert them to SI units and convert the result to the target unit."""

AGENT_REVISE = """The tools found problems with your solution:

{report}

Think about what caused each problem, then fix it. A failed check can also mean that a
declared unit or an expected limit was wrong. Reply again in three parts: your reasoning,
a corrected ```json plan and a corrected ```python program that defines answer_expr
symbolically (no values, no .subs() with values, no unit conversions)."""
