"""Pilot operators (spec §5.6). Each returns PASS, FAIL or UNKNOWN.

A numeric fact may be an exact number or a Range. With a Range the result is PASS only
if *every* value in the range satisfies the condition, FAIL only if *no* value does, and
UNKNOWN otherwise.
"""
from typing import Any

from app.eligibility.facts import MISSING, Range

PASS, FAIL, UNKNOWN, NOT_APPLICABLE = "PASS", "FAIL", "UNKNOWN", "NOT_APPLICABLE"

OPERATORS = {"EQ", "NEQ", "GT", "GTE", "LT", "LTE", "IN", "NOT_IN", "BETWEEN", "EXISTS"}
NUMERIC_OPS = {"GT", "GTE", "LT", "LTE", "BETWEEN"}


def _as_range(fact: Any) -> Range:
    return fact if isinstance(fact, Range) else Range(float(fact), float(fact))


def _tri(all_ok: bool, none_ok: bool) -> str:
    if all_ok:
        return PASS
    if none_ok:
        return FAIL
    return UNKNOWN


def evaluate_operator(operator: str, fact: Any, value: Any) -> str:
    if operator == "EXISTS":
        return PASS if fact is not MISSING else UNKNOWN
    if fact is MISSING:
        return UNKNOWN

    if operator in NUMERIC_OPS:
        r = _as_range(fact)
        if operator == "GTE":
            return _tri(r.lo >= value, r.hi < value)
        if operator == "GT":
            return _tri(r.lo > value, r.hi <= value)
        if operator == "LTE":
            return _tri(r.hi <= value, r.lo > value)
        if operator == "LT":
            return _tri(r.hi < value, r.lo >= value)
        if operator == "BETWEEN":
            low, high = value
            return _tri(r.lo >= low and r.hi <= high, r.hi < low or r.lo > high)

    if isinstance(fact, Range):
        if not fact.exact:
            return UNKNOWN
        fact = fact.lo
    if operator == "EQ":
        return PASS if fact == value else FAIL
    if operator == "NEQ":
        return PASS if fact != value else FAIL
    if operator == "IN":
        return PASS if fact in value else FAIL
    if operator == "NOT_IN":
        return PASS if fact not in value else FAIL
    raise ValueError(f"Unsupported operator: {operator}")
