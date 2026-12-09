"""End-to-end tests of every condition with a scripted (fake) model."""
from physcheck.grader import grade
from physcheck.llm import ScriptedLLM
from physcheck.methods import run_method

ITEM = {"id": "t-1", "subject": "ClassicalMechanics", "unit": "m/s^2",
        "answer": "\\boxed{3.27}", "answer_type": "NV",
        "problem": "Atwood machine with m1 = 4 kg and m2 = 2 kg. Find the acceleration."}

PLAN = """```json
{"knowns": [{"symbol": "m1", "value": 4, "unit": "kg"}, {"symbol": "m2", "value": 2, "unit": "kg"}],
 "constants": [{"symbol": "g", "value": 9.81, "unit": "m/s^2"}],
 "target": {"symbol": "a", "unit": "m/s^2"},
 "principles": ["Newton's second law"],
 "limits": [{"symbol": "m2", "to": "0", "expected": "g", "why": "free fall"},
            {"symbol": "m1", "to": "0", "expected": "-g", "why": "m2 falls freely"}]}
```
"""
WRONG = "a = (m1-m2) g / m1. So the final answer is \\boxed{4.905}.\n" + PLAN + "```python\nm1, m2, g = symbols('m1 m2 g', positive=True)\nanswer_expr = (m1 - m2)*g/m1\n```"
RIGHT = "a = (m1-m2) g / (m1+m2). So the final answer is \\boxed{3.27}.\n" + PLAN + "```python\nm1, m2, g = symbols('m1 m2 g', positive=True)\nanswer_expr = (m1 - m2)*g/(m1 + m2)\n```"


def agent_reply(conv, j):
    # first attempt wrong, revision right
    return RIGHT if "tools found problems" in conv[-1]["content"] else WRONG


def test_agent_repairs_after_limit_check():
    rec = run_method("P", [ITEM], ScriptedLLM(agent_reply))[0]
    assert rec["calls"] == 2
    assert not grade(rec["first_pred"], ITEM["answer"], "NV")
    assert grade(rec["pred"], ITEM["answer"], "NV")
    first = rec["trace"][0]
    assert first["dim"]["passed"] and not first["lim"]["passed"]


def test_dimension_only_agent_misses_this_error():
    rec = run_method("P-D", [ITEM], ScriptedLLM(agent_reply))[0]
    assert rec["calls"] == 1 and not grade(rec["pred"], ITEM["answer"], "NV")


def test_text_baselines():
    cot = lambda conv, j: "a = 9.81*2/6\nSo the final answer is \\boxed{3.27}."
    for name in ["B0", "B1", "B2"]:
        rec = run_method(name, [ITEM], ScriptedLLM(cot))[0]
        assert grade(rec["pred"], ITEM["answer"], "NV"), (name, rec["pred"])


def test_code_baselines():
    pot = lambda conv, j: "```python\nprint(9.81*2/6)\n```"
    for name in ["B3", "B4"]:
        rec = run_method(name, [ITEM], ScriptedLLM(pot))[0]
        assert grade(rec["pred"], ITEM["answer"], "NV"), (name, rec["pred"])


def test_agent_symbol_names_and_missing_constant():
    from physcheck.methods import evaluate_attempt
    item = {"unit": "m/s^2", "problem": "", "subject": "x", "id": "e"}
    plan = ('```json\n{"knowns": [{"symbol": "q", "value": 2e-6, "unit": "C"},'
            '{"symbol": "E", "value": 500, "unit": "V/m"}, {"symbol": "m", "value": 1e-3, "unit": "g"}],'
            '"target": {"symbol": "a", "unit": "m/s^2"}, "limits": [{"symbol": "E", "to": "0", "expected": "0"}]}\n```\n')
    code = "```python\nq, E, m = symbols('q E m', positive=True)\nanswer_expr = q*E/m\n```"
    att = evaluate_attempt("So the final answer is \\boxed{1000}.\n" + plan + code, item, True, True)
    assert att["passed"], att
    assert abs(att["value"] - 2e-6 * 500 / 1e-6) < 1e-6  # m = 1 mg -> a = 1000 m/s^2
    # a symbol used but never declared is reported back ...
    code2 = "```python\nq, E, m, k = symbols('q E m k', positive=True)\nanswer_expr = q*E/m + k\n```"
    att2 = evaluate_attempt(plan + code2, item, True, True)
    assert not att2["passed"] and any("no value" in e for e in att2["errors"])
    # ... unless it is a well-known constant with an unambiguous name
    code3 = "```python\nq, E, m, g = symbols('q E m g', positive=True)\nanswer_expr = q*E/m + g\n```"
    att3 = evaluate_attempt(plan + code3, item, True, True)
    assert att3["filled"] == ["g"] and abs(att3["formula_value"] - (1000 + 9.8)) < 1e-6


def test_agent_function_protocol():
    from physcheck.methods import evaluate_attempt
    # the function's parameters are plan symbols; g is used without being a parameter
    code = ("```python\nimport sympy as sp\n\ndef answer(m1, m2):\n"
            "    return (m1 - m2) * g / (m1 + m2)\n```")
    att = evaluate_attempt("\\boxed{3.27}\n" + PLAN + code, ITEM, True, True)
    assert att["passed"] and att["agree"] and abs(att["formula_value"] - 9.81 * 2 / 6) < 1e-9, att
    # a formula that does not reproduce the boxed answer is reported, and nothing passes
    att = evaluate_attempt("\\boxed{5.0}\n" + PLAN + code, ITEM, True, True)
    assert att["agree"] is False and att["value"] == 5.0 and not att["passed"]
    # a plain number is taken as given in the target unit and cannot be checked
    item = dict(ITEM, unit="km")
    plain = PLAN.replace('"unit": "m/s^2"}', '"unit": "km"}') + "```python\ndef answer():\n    return 3.27\n```"
    att = evaluate_attempt(plain, item, True, True)
    assert att["plain"] and att["value"] == 3.27 and not att["passed"]


def test_program_block_not_output_block():
    from physcheck.methods import DEFINES_ANSWER, PRINTS, code_block
    reply = "```python\nx = 2\nprint(x)\n```\nOutput:\n```python\n2\n```"
    assert code_block(reply, "python", PRINTS).startswith("x = 2")
    reply = "```python\nanswer_expr = a\n```\n```python\n3.0\n```"
    assert code_block(reply, "python", DEFINES_ANSWER).startswith("answer_expr")


def test_plan_values_may_be_short_expressions():
    from physcheck.methods import _number
    assert abs(_number("4*pi*1e-7") - 1.2566370614359173e-06) < 1e-15
    assert abs(_number("sp.pi") - 3.141592653589793) < 1e-12


def test_selection_keeps_first_answer_unless_tools_vouch_for_a_later_one():
    from physcheck.methods import _rank
    dim_ok = {"passed": True}
    dim_bad = {"passed": False}
    first = {"value": 1.0, "errors": [], "dim": dim_ok, "lim": dim_bad, "agree": True}
    same = {"value": 2.0, "errors": [], "dim": dim_ok, "lim": dim_bad, "agree": True}
    better = {"value": 3.0, "errors": [], "dim": dim_ok, "lim": dim_ok, "agree": True}
    assert not _rank(same, True, True) > _rank(first, True, True)
    assert _rank(better, True, True) > _rank(first, True, True)
    # with only the dimension tool on, a limit pass is not a reason to switch
    assert not _rank(better, True, False) > _rank(first, True, False)
    # checks on a formula that does not reproduce the answer do not count
    unrelated = dict(better, agree=False)
    assert not _rank(unrelated, True, True) > _rank(first, True, True)


def test_agent_angle_conversions_are_not_done_twice():
    from physcheck.methods import evaluate_attempt
    item = {"unit": "m", "problem": "", "subject": "x", "id": "a"}
    plan = ('```json\n{"knowns": [{"symbol": "v", "value": 10, "unit": "m/s"},'
            '{"symbol": "theta", "value": 30, "unit": "deg"}],'
            '"constants": [{"symbol": "g", "value": 9.8, "unit": "m/s^2"}],'
            '"target": {"symbol": "R", "unit": "m"}, "limits": []}\n```\n')
    for body in ["v**2 * sp.sin(2 * sp.rad(theta)) / g", "v**2 * sp.sin(2 * theta) / g"]:
        code = f"```python\nimport sympy as sp\ndef answer(v, theta, g):\n    return {body}\n```"
        att = evaluate_attempt(plan + code, item, True, False)
        assert abs(att["value"] - 100 * 0.8660254 / 9.8) < 1e-4, (body, att["value"])


def test_ablations_reuse_the_first_reply():
    first = {ITEM["id"]: {"text": WRONG, "prompt_tokens": 100, "completion_tokens": 50}}
    calls = []

    def reply(conv, j):
        calls.append(conv[-1]["content"])
        return RIGHT
    rec = run_method("P-L", [ITEM], ScriptedLLM(reply), first_attempts=first)[0]
    assert rec["trace"][0]["reused"] and rec["trace"][0]["text"] == WRONG
    assert len(calls) == 1 and "tools found problems" in calls[0]  # only the revision
    assert rec["calls"] == 2 and rec["prompt_tokens"] >= 100
