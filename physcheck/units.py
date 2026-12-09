"""Units and physical dimensions.

A *dimension* is stored as a dict from base dimension to an exponent,
for example velocity = {"length": 1, "time": -1}. Exponents are
Fractions so that sqrt(length) is exact.

We use pint only to read unit strings such as "kg*m/s^2" or "km/h";
everything after that is plain Python so the checks are easy to follow.
"""
from __future__ import annotations

import os
import re
from fractions import Fraction

import pint

UREG = pint.UnitRegistry()
Q_ = UREG.Quantity

BASE_DIMS = ["length", "mass", "time", "current", "temperature", "substance", "luminosity"]
_SHORT = {"length": "L", "mass": "M", "time": "T", "current": "I",
          "temperature": "Θ", "substance": "N", "luminosity": "J"}

DIMENSIONLESS: dict[str, Fraction] = {}


def _outer_parens(u: str) -> bool:
    """True if the first "(" closes at the very end, as in "(m/s)" but not "(m)/(s)"."""
    depth = 0
    for i, ch in enumerate(u):
        depth += ch == "("
        depth -= ch == ")"
        if depth == 0 and i < len(u) - 1:
            return False
    return True


# Words a model writes as the "unit" of a plain count. pint would read "turn" or
# "cycle" as an angle of 2*pi rad, which multiplies a solenoid's N by 2*pi.
COUNT_WORDS = {
    "turn", "turns", "loop", "loops", "winding", "windings", "coil", "coils", "count",
    "counts", "number", "times", "cycle", "cycles", "piece", "pieces", "item", "items",
    "particle", "particles", "electron", "electrons", "photon", "photons", "atom", "atoms",
    "molecule", "molecules", "ion", "ions", "person", "people", "unitless", "unit",
    "units", "slit", "slits", "line", "lines", "plate", "plates", "step", "steps",
}


def harness_fixes() -> bool:
    """Fixes for bugs found after the test run (README, "Known issues"). They are off by
    default, so that the stored results are reproduced exactly; PHYSCHECK_FIXES=1 turns them
    on (scripts/reeval.py measures their effect on the stored replies)."""
    return os.environ.get("PHYSCHECK_FIXES") == "1"


def _fix_latex_unit(u: str) -> str:
    # \mathrm{m/s}^{2} is typeset m/s^2: the exponent belongs to the last unit, not the group
    u = re.sub(r"\\(?:mathrm|text|rm)\s*\{([^{}]*)\}\s*(?=\^)", r"\1", u)
    # \mu \mathrm{C} is a microcoulomb (pint: uC); \mathrm{k}\Omega is a kiloohm
    u = re.sub(r"(?:\\mu|μ)\s*(?:\\(?:mathrm|text|rm)\s*)?\{?\s*([A-Za-z]+)\s*\}?", r"u\1", u)
    u = re.sub(r"(?:\\(?:mathrm|text|rm)\s*)?\{\s*([kMG])\s*\}\s*(?:\\Omega|Ω)", r"\1ohm", u)
    # J/kg°C means J/(kg °C)
    u = re.sub(r"/\s*([A-Za-z]+)\s*(?:°|\^\s*\\circ|\^\s*\{\s*\\circ\s*\})\s*C\b",
               r"/(\1*delta_degC)", u)
    return re.sub(r"\bOmega\b", "ohm", u)


def clean_unit(unit: str | None) -> str:
    """Turn LaTeX-ish unit strings from the dataset or the model into pint syntax."""
    if unit is None:
        return ""
    u = str(unit).strip().strip("$").strip()
    if harness_fixes():
        u = _fix_latex_unit(u)
    u = re.sub(r"\{\s*\}\s*\^\s*\{?\s*\\circ\s*\}?\s*(\\mathrm\{)?\s*C\}?", "degC", u)  # {}^{\circ}C
    u = re.sub(r"\^\s*\{?\s*\\circ\s*\}?\s*(\\mathrm\{)?\s*C\}?", "degC", u)
    u = re.sub(r"(\{\s*\})?\s*\^\s*\{\s*\\circ\s*\}", "deg", u)  # {}^{\circ} alone: degrees
    u = re.sub(r"\\(mathrm|text|rm|operatorname|mathit)\s*", "", u)  # keep the braces' content
    for a, b in [("\\,", " "), (r"\;", " "), ("~", " "), ("\\cdot", "*"), ("\\times", "*"),
                 ("\\Omega", "ohm"), ("Ω", "ohm"), ("Ohm", "ohm"), ("·", "*"), ("−", "-"),
                 ("⁻¹", "^-1"), ("⁻²", "^-2"), ("⁻³", "^-3"), ("²", "^2"), ("³", "^3"),
                 ("\\mu", "u"), ("μ", "u"), ("^\\circ", "deg"), ("°", "deg"),
                 ("\\left", ""), ("\\right", ""), ("{", "("), ("}", ")"), ("\\", "")]:
        u = u.replace(a, b)
    u = re.sub(r"\s+", " ", u.replace("()", "")).strip()
    while u.startswith("(") and u.endswith(")") and _outer_parens(u):
        u = u[1:-1].strip()
    if u != "degC" and "degC" in u:  # inside a compound unit a degree is a difference
        # (with the fixes, cleaning twice no longer gives delta_delta_degC)
        u = re.sub(r"(?<!delta_)degC", "delta_degC", u) if harness_fixes() \
            else u.replace("degC", "delta_degC")
    if u in ("", "1", "-", "none", "None", "dimensionless") or u.lower() in COUNT_WORDS:
        return ""
    if u in ("degC", "degree C", "deg C"):
        return "degC"
    if u in ("K", "k"):
        return "kelvin"
    return u


def parse_dimension(unit: str | None) -> dict[str, Fraction]:
    """Unit string -> dimension dict. '' or '1' means dimensionless."""
    u = clean_unit(unit)
    if not u:
        return {}
    dimensionality = UREG.parse_expression(u).dimensionality
    out = {}
    for key, power in dimensionality.items():
        name = key.strip("[]")
        if name not in BASE_DIMS:
            raise ValueError(f"unsupported base dimension {key} in '{unit}'")
        out[name] = Fraction(power).limit_denominator(12)
    return {k: v for k, v in out.items() if v != 0}


def dim_mul(a: dict, b: dict) -> dict:
    out = dict(a)
    for k, v in b.items():
        out[k] = out.get(k, Fraction(0)) + v
    return {k: v for k, v in out.items() if v != 0}


def dim_pow(a: dict, p: Fraction) -> dict:
    return {k: v * p for k, v in a.items() if v * p != 0}


def dim_str(d: dict) -> str:
    if not d:
        return "1 (dimensionless)"
    parts = []
    for k in BASE_DIMS:
        if k in d:
            p = d[k]
            parts.append(_SHORT[k] if p == 1 else f"{_SHORT[k]}^{p}")
    return " ".join(parts)


def to_si(value: float, unit: str | None) -> float:
    """Express a value given in `unit` in SI base units (magnitude only)."""
    u = clean_unit(unit)
    if not u:
        return float(value)
    return float(Q_(value, u).to_base_units().magnitude)


def from_si(value_si: float, unit: str | None) -> float:
    """Inverse of to_si: SI base magnitude -> magnitude in `unit`."""
    u = clean_unit(unit)
    if not u:
        return float(value_si)
    base_unit = Q_(1.0, u).to_base_units().units
    return float(Q_(value_si, base_unit).to(u).magnitude)


# Constants the harness fills in when the agent uses one of these names in its
# result without declaring it in the plan. Only names that cannot mean anything
# else are listed (not c, h, e, R or sigma, which often name other quantities).
# name -> (value, unit)
WELL_KNOWN = {
    "g": (9.8, "m/s^2"),
    "G": (6.674e-11, "m^3/(kg*s^2)"),
    "k_B": (1.380649e-23, "J/K"),
    "N_A": (6.02214076e23, "1/mol"),
    "epsilon_0": (8.8541878128e-12, "F/m"),
    "mu_0": (1.25663706212e-6, "H/m"),
    "hbar": (1.054571817e-34, "J*s"),
    "m_e": (9.1093837015e-31, "kg"),
    "m_p": (1.67262192369e-27, "kg"),
}
