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
WRONG = PLAN + "```python\nm1, m2, g = symbols('m1 m2 g', positive=True)\nanswer_expr = (m1 - m2)*g/m1\n```"
RIGHT = PLAN + "```python\nm1, m2, g = symbols('m1 m2 g', positive=True)\nanswer_expr = (m1 - m2)*g/(m1 + m2)\n```"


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
