"""Eligibility engine tests. E1–E4 from spec §15.2 plus operator and validator coverage.
E5–E7 need the database and live in tests/api/test_assessments.py.

All rule values below are fictional test fixtures, not real scheme rules.
"""
from datetime import date

import pytest

from app.eligibility.evaluator import (MORE_INFORMATION_REQUIRED, NOT_ELIGIBLE, POTENTIALLY_ELIGIBLE, assess)
from app.eligibility.facts import MISSING, Range, build_facts, income_band_range
from app.eligibility.operators import FAIL, PASS, UNKNOWN, evaluate_operator
from app.eligibility.validators import RuleValidationError, validate_rule

TODAY = date(2026, 12, 2)

RULE = {
    "rule_version": 3, "logic": "AND",
    "conditions": [
        {"id": "age_min", "field": "age_years", "operator": "GTE", "value": 18, "source_ref": "doc-version-21:p4"},
        {"id": "state", "field": "state_code", "operator": "IN", "value": ["MP"], "source_ref": "doc-version-21:p4"},
        {"id": "income_limit", "field": "annual_family_income", "operator": "LTE", "value": 250000,
         "source_ref": "doc-version-21:p5"},
    ],
}
FULL = {"date_of_birth": "2001-05-14", "state_code": "MP", "annual_family_income": 120000}


def run(profile, rule=RULE):
    return assess(profile, rule, scheme_id="s1", profile_version=1, rule_version=3, today=TODAY)


def outcomes(result):
    return {c["id"]: c["outcome"] for c in result["conditions"]}


def test_e1_all_pass():
    r = run(FULL)
    assert r["status"] == POTENTIALLY_ELIGIBLE
    assert set(outcomes(r).values()) == {PASS}
    assert r["missing_fields"] == []


def test_e2_one_mandatory_fail():
    r = run({**FULL, "state_code": "RJ"})
    assert r["status"] == NOT_ELIGIBLE
    assert outcomes(r)["state"] == FAIL
    assert "Madhya Pradesh" in r["summary"]


def test_e3_missing_value_needs_information():
    r = run({**FULL, "date_of_birth": None})
    assert r["status"] == MORE_INFORMATION_REQUIRED
    assert r["missing_fields"] == ["date_of_birth"]


def test_e4_missing_income_is_unknown_not_zero():
    profile = {k: v for k, v in FULL.items() if k != "annual_family_income"}
    r = run(profile)
    assert outcomes(r)["income_limit"] == UNKNOWN
    assert r["status"] == MORE_INFORMATION_REQUIRED
    assert "annual_family_income_band" in r["missing_fields"]


def test_fail_beats_unknown():
    r = run({"date_of_birth": None, "state_code": "RJ", "annual_family_income": 1})
    assert r["status"] == NOT_ELIGIBLE
    assert r["missing_fields"] == []


def test_income_band_inside_limit_passes():
    r = run({**FULL, "annual_family_income": None, "annual_family_income_band": "200000_250000"})
    assert outcomes(r)["income_limit"] == PASS  # band upper bound is exclusive: max 249,999


def test_income_band_spanning_limit_is_unknown():
    rule = {**RULE, "conditions": [{**RULE["conditions"][2], "value": 150000}]}
    r = run({"annual_family_income_band": "100000_200000"}, rule)
    assert r["status"] == MORE_INFORMATION_REQUIRED


def test_income_band_above_limit_fails():
    r = run({**FULL, "annual_family_income": None, "annual_family_income_band": "300000_500000"})
    assert outcomes(r)["income_limit"] == FAIL


def test_age_boundary_birthday():
    rule = {"logic": "AND", "conditions": [{"id": "a", "field": "age_years", "operator": "GTE", "value": 18}]}
    assert run({"date_of_birth": "2008-12-02"}, rule)["status"] == POTENTIALLY_ELIGIBLE  # 18 today
    assert run({"date_of_birth": "2008-12-03"}, rule)["status"] == NOT_ELIGIBLE  # 18 tomorrow


def test_nested_or_group():
    rule = {"logic": "AND", "conditions": [
        {"field": "state_code", "operator": "EQ", "value": "MP"},
        {"logic": "OR", "conditions": [
            {"field": "occupation_code", "operator": "EQ", "value": "FARMER"},
            {"field": "occupation_code", "operator": "EQ", "value": "AGRICULTURAL_WORKER"}]}]}
    assert run({"state_code": "MP", "occupation_code": "AGRICULTURAL_WORKER"}, rule)["status"] == POTENTIALLY_ELIGIBLE
    assert run({"state_code": "MP", "occupation_code": "STUDENT"}, rule)["status"] == NOT_ELIGIBLE
    r = run({"state_code": "MP"}, rule)
    assert r["status"] == MORE_INFORMATION_REQUIRED
    assert r["missing_fields"] == ["occupation_code"]


def test_or_pass_hides_unknown_sibling():
    rule = {"logic": "OR", "conditions": [
        {"field": "gender", "operator": "EQ", "value": "FEMALE"},
        {"field": "age_years", "operator": "GTE", "value": 60}]}
    r = run({"gender": "FEMALE"}, rule)
    assert r["status"] == POTENTIALLY_ELIGIBLE
    assert r["missing_fields"] == []


def test_optional_condition_never_blocks():
    rule = {"logic": "AND", "conditions": [
        {"field": "state_code", "operator": "EQ", "value": "MP"},
        {"id": "pref", "field": "location_type", "operator": "EQ", "value": "RURAL", "mandatory": False}]}
    r = run({"state_code": "MP", "location_type": "URBAN"}, rule)
    assert r["status"] == POTENTIALLY_ELIGIBLE
    assert outcomes(r)["pref"] == FAIL


def test_applies_if_not_applicable_branch():
    rule = {"logic": "AND", "conditions": [
        {"field": "state_code", "operator": "EQ", "value": "MP"},
        {"id": "land", "field": "landholding_band", "operator": "EXISTS", "value": True,
         "applies_if": {"field": "occupation_code", "operator": "EQ", "value": "FARMER"}}]}
    r = run({"state_code": "MP", "occupation_code": "STUDENT"}, rule)
    assert outcomes(r)["land"] == "NOT_APPLICABLE"
    assert r["status"] == POTENTIALLY_ELIGIBLE
    r = run({"state_code": "MP", "occupation_code": "FARMER"}, rule)
    assert r["status"] == MORE_INFORMATION_REQUIRED and r["missing_fields"] == ["landholding_band"]


def test_not_provided_codes_are_missing():
    facts = build_facts({"social_category": "NOT_PROVIDED", "location_type": "UNKNOWN"}, TODAY)
    assert facts["social_category"] is MISSING and facts["location_type"] is MISSING


def test_explanation_shape_matches_spec():
    r = run(FULL)
    assert {"scheme_id", "status", "summary", "profile_version", "rule_version", "conditions",
            "missing_fields", "source_refs", "assessed_at"} <= set(r)
    assert r["source_refs"] == ["doc-version-21:p4", "doc-version-21:p5"]
    assert r["assessed_at"].endswith("Z")


def test_deterministic():
    from datetime import datetime, timezone
    now = datetime(2026, 12, 2, 10, tzinfo=timezone.utc)
    assert assess(FULL, RULE, now=now) == assess(FULL, RULE, now=now)


@pytest.mark.parametrize("op,fact,value,expected", [
    ("GT", 5, 4, PASS), ("GT", 4, 4, FAIL), ("LT", 3, 4, PASS), ("NEQ", "A", "B", PASS),
    ("NOT_IN", "MP", ["RJ"], PASS), ("NOT_IN", "MP", ["MP"], FAIL),
    ("BETWEEN", 30, [18, 60], PASS), ("BETWEEN", 61, [18, 60], FAIL),
    ("BETWEEN", Range(50, 70), [18, 60], UNKNOWN), ("EXISTS", "x", True, PASS), ("EXISTS", MISSING, True, UNKNOWN),
    ("EQ", MISSING, "MP", UNKNOWN), ("EQ", Range(5, 5), 5, PASS), ("EQ", Range(5, 9), 5, UNKNOWN),
])
def test_operators(op, fact, value, expected):
    assert evaluate_operator(op, fact, value) == expected


def test_income_band_parsing():
    assert income_band_range("800000_PLUS").hi == float("inf")
    assert income_band_range("0_100000") == Range(0, 99999)
    assert income_band_range("bogus") is None


@pytest.mark.parametrize("bad", [
    {"logic": "XOR", "conditions": [{"field": "state_code", "operator": "EQ", "value": "MP"}]},
    {"logic": "AND", "conditions": []},
    {"logic": "AND", "conditions": [{"field": "salary", "operator": "EQ", "value": 1}]},
    {"logic": "AND", "conditions": [{"field": "state_code", "operator": "GTE", "value": "MP"}]},
    {"logic": "AND", "conditions": [{"field": "state_code", "operator": "EQ", "value": "ZZ"}]},
    {"logic": "AND", "conditions": [{"field": "age_years", "operator": "BETWEEN", "value": [60, 18]}]},
    {"logic": "AND", "conditions": [{"field": "age_years", "operator": "GTE", "value": "18"}]},
    {"logic": "AND", "conditions": [{"field": "age_years", "operator": "GTE", "value": 18, "code": "import os"}]},
    {"logic": "AND", "conditions": [{"field": "age_years", "operator": "GTE", "value": 18, "mandatory": False}]},
    {"logic": "AND", "conditions": [{"logic": "AND", "conditions": [{"logic": "AND", "conditions": [
        {"logic": "AND", "conditions": [{"logic": "AND", "conditions": [
            {"field": "age_years", "operator": "GTE", "value": 1}]}]}]}]}]},
])
def test_validator_rejects(bad):
    with pytest.raises(RuleValidationError):
        validate_rule(bad)


def test_validator_assigns_ids_and_defaults():
    rule = validate_rule({"conditions": [{"field": "state_code", "operator": "EQ", "value": "MP"}]})
    assert rule["logic"] == "AND"
    assert rule["conditions"][0]["id"] and rule["conditions"][0]["mandatory"] is True


def test_hindi_assessment_and_localize_explanation():
    from app.eligibility.evaluator import localize_explanation
    en_res = assess(FULL, RULE, scheme_id="s1", profile_version=1, rule_version=3, today=TODAY)
    hi_res = assess(FULL, RULE, scheme_id="s1", profile_version=1, rule_version=3, today=TODAY, lang="hi")
    assert hi_res["status"] == POTENTIALLY_ELIGIBLE
    assert "प्रोफ़ाइल" in hi_res["summary"]
    assert "मध्य प्रदेश" in hi_res["conditions"][1]["requirement"]

    converted = localize_explanation(en_res, lang="hi", rule_json=RULE)
    assert converted["summary"] == hi_res["summary"]
    assert [c["requirement"] for c in converted["conditions"]] == [c["requirement"] for c in hi_res["conditions"]]
