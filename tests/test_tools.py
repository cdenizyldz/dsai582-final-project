"""Unit tests for the tools and the grader. Run: python -m pytest -q"""
import math

from physcheck.dimensions import check_dimensions
from physcheck.grader import grade, last_boxed, parse_number
from physcheck.limits import check_limits
from physcheck.runner import AGENT_EPILOGUE, extract_agent_expr, run_python
from physcheck.units import clean_unit, from_si, parse_dimension, to_si


# ---------------- units
def test_units_roundtrip():
    assert math.isclose(to_si(36, "km/h"), 10.0)
    assert math.isclose(from_si(10.0, "km/h"), 36.0)
    assert math.isclose(to_si(5, "cm"), 0.05)


def test_latex_units():
    assert parse_dimension("\\mathrm{m/s}") == parse_dimension("m/s")
    assert parse_dimension("m \\cdot s^{-1}") == parse_dimension("m/s")
    assert parse_dimension("1") == {}
    assert clean_unit("$\\mathrm{J}$") == "J"


# ---------------- dimension check
UNITS = {"g": "m/s^2", "h": "m", "m": "kg", "v": "m/s", "k": "N/m", "t": "s", "x": "m"}


def test_dimension_pass():
    r = check_dimensions("sqrt(2*g*h)", UNITS, "m/s")
    assert r["passed"], r


def test_dimension_wrong_result():
    r = check_dimensions("2*g*h", UNITS, "m/s")
    assert not r["passed"]
    assert "target" in r["messages"][-1]


def test_dimension_inhomogeneous_sum():
    r = check_dimensions("v + g", UNITS, "m/s")
    assert not r["passed"]
    assert any("not homogeneous" in m for m in r["messages"])


def test_dimension_function_argument():
    ok = check_dimensions("x*cos(sqrt(k/m)*t)", UNITS, "m")
    bad = check_dimensions("x*cos(k*t)", UNITS, "m")
    assert ok["passed"], ok
    assert not bad["passed"]


def test_dimension_unknown_symbol_is_reported():
    r = check_dimensions("q*h", UNITS, "m")
    assert not r["passed"] and r.get("error")


# ---------------- limit check
def test_limits_atwood():
    # a = (m1 - m2) g / (m1 + m2): m2 -> 0 gives free fall, equal masses give 0
    expr = "(m1 - m2)*g/(m1 + m2)"
    cases = [{"symbol": "m2", "to": "0", "expected": "g"},
             {"symbol": "m1", "to": "oo", "expected": "g"}]
    r = check_limits(expr, cases, ["m1", "m2", "g"])
    assert r["passed"], r


def test_limits_catch_error():
    wrong = "(m1 - m2)*g/m1"  # missing m2 in the denominator
    cases = [{"symbol": "m1", "to": "0", "expected": "-oo"},
             {"symbol": "m2", "to": "oo", "expected": "-g"}]
    r = check_limits(wrong, cases, ["m1", "m2", "g"])
    assert not r["passed"]


def test_limits_no_cases():
    r = check_limits("g*t", [], ["g", "t"])
    assert not r["passed"] and r.get("error")


# ---------------- runner
def test_runner_and_epilogue():  # noqa
    code = "h, g = symbols('h g', positive=True)\nanswer_expr = sqrt(2*g*h)"
    res = run_python(code, epilogue=AGENT_EPILOGUE)
    assert res["ok"], res
    out = extract_agent_expr(res["stdout"])
    assert out["expr"] == "sqrt(2)*sqrt(g)*sqrt(h)"
    assert "Symbol('g', positive=True)" in out["srepr"]


def test_runner_blocks_network_and_timeout():
    net = run_python("import socket\nsocket.create_connection(('example.com', 80))")
    assert not net["ok"] and "network" in net["stderr"]
    slow = run_python("while True: pass", timeout=2)
    assert slow["timeout"]


# ---------------- grader
def test_parse_number():
    assert parse_number("3.2 \\times 10^{4}") == 32000.0
    assert parse_number("1.5e-3") == 0.0015
    assert math.isclose(parse_number("\\frac{1}{2}"), 0.5)
    assert parse_number("12.5 \\mathrm{m/s}") == 12.5
    assert parse_number("12.5 m/s") == 12.5
    assert math.isclose(parse_number("2/3"), 2 / 3)
    assert parse_number("v = 4") == 4.0
    assert parse_number("abc") is None


def test_grade_numeric_tolerance():
    assert grade("9.85", "\\boxed{9.8}", "NV")      # 0.5 % off
    assert not grade("10.1", "\\boxed{9.8}", "NV")  # 3 % off
    assert last_boxed("So the final answer is \\boxed{\\frac{1}{2}}.") == "\\frac{1}{2}"


def test_grade_expression():
    assert grade("\\sqrt{2 g h}", "\\sqrt{2gh}".replace("gh", "g h"), "EX")
    assert grade("m_1 g", "g m1", "EX")
    assert not grade("2 g h", "\\sqrt{2 g h}", "EX")


def test_count_units_are_plain_numbers():
    from physcheck.units import clean_unit, to_si
    assert clean_unit("turns") == ""
    assert to_si(1000, "turns") == 1000.0          # not 1000 * 2*pi rad
    assert abs(to_si(60, "revolution/minute") - 2 * 3.141592653589793) < 1e-9


def test_limit_expectations_with_wrong_units_are_set_aside():
    from physcheck.dimensions import screen_limit_cases
    units = {"m1": "kg", "m2": "kg", "g": "m/s^2"}
    cases = [{"symbol": "m2", "to": "0", "expected": "g"},          # acceleration, not force
             {"symbol": "m2", "to": "0", "expected": "m1*g"},       # a force: kept
             {"symbol": "m1", "to": "0", "expected": "0"},          # 0 fits any unit
             {"symbol": "m1", "to": "oo", "expected": "mu*g"}]      # unknown symbol
    keep, skipped = screen_limit_cases(cases, units, "N")
    assert [c["expected"] for c in keep] == ["m1*g", "0"]
    assert len(skipped) == 2


def test_harness_fixes_are_off_by_default_and_fix_units(monkeypatch):
    # off: the frozen behaviour that produced the reported results
    monkeypatch.delenv("PHYSCHECK_FIXES", raising=False)
    assert clean_unit(r"\mathrm{m/s}^{2}") == "(m/s)^(2)"
    # on: the exponent belongs to the last unit, micro and kilo prefixes are read
    monkeypatch.setenv("PHYSCHECK_FIXES", "1")
    assert parse_dimension(r"\mathrm{m/s}^{2}") == parse_dimension("m/s^2")
    assert parse_dimension(r"\text{W/m}^2") == parse_dimension("W/m^2")
    assert parse_dimension(r"\mu \mathrm{C}") == parse_dimension("C")
    assert parse_dimension(r"\mathrm{k}\Omega") == parse_dimension("ohm")
    assert parse_dimension("J/kg°C") == parse_dimension("J/(kg*K)")
    unit = r"\mathrm{cal} /\left(\mathrm{s} \cdot \mathrm{cm} \cdot{ }^{\circ} \mathrm{C}\right)"
    assert clean_unit(clean_unit(unit)) == clean_unit(unit)  # cleaning twice is harmless
    assert parse_dimension(clean_unit(unit)) == parse_dimension("W/(m*K)")


def test_harness_fix_indented_code_block(monkeypatch):
    from physcheck.methods import code_block
    reply = "3. FORMULA:\n   ```python\n   def answer(m):\n       return m\n   ```"
    monkeypatch.delenv("PHYSCHECK_FIXES", raising=False)
    assert code_block(reply, "python").startswith("   def")  # frozen: Python refuses it
    monkeypatch.setenv("PHYSCHECK_FIXES", "1")
    assert code_block(reply, "python").startswith("def answer")
