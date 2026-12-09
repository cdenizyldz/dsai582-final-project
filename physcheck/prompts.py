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

You solve this problem as an agent. Executable tools will check your work afterwards:
a dimension checker and a limiting-case checker. Work in two steps.

STEP 1 - PLAN. Write one JSON object in a ```json block with these keys:
  "knowns":    list of {{"symbol": str, "value": number, "unit": str}} for every given quantity,
               converted to plain unit strings such as "kg", "m/s^2", "J", "K", "C", "1" (dimensionless);
  "constants": list of {{"symbol": str, "value": number, "unit": str}} for any physical constants you use (e.g. g);
  "target":    {{"symbol": str, "unit": {unit}}};
  "principles": list of the physical laws you will apply;
  "limits":    up to 3 limiting cases {{"symbol": str, "to": "0", "oo", a number or another symbol,
               "expected": expression the RESULT must reduce to, "why": str}}.
Symbol names must be valid Python identifiers (e.g. m1, v0, theta, k_B).

STEP 2 - SOLVE. Write a Python program in a ```python block. Declare every symbol with
sympy.symbols(..., positive=True), derive the result SYMBOLICALLY in terms of the symbols
from "knowns" and "constants" only, and assign it to a variable named answer_expr.
Do NOT insert numbers; the tools substitute the values from your plan."""

AGENT_REVISE = """The tools found problems with your solution:

{report}

Reconsider the plan and the derivation (a failed check can also mean that a declared unit
or an expected limit was wrong). Reply again with BOTH a corrected ```json plan and a
corrected ```python program that defines answer_expr."""
