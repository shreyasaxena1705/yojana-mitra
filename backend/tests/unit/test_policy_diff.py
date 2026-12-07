"""Policy change detection test set (spec §15.4). Old/new pairs are invented fixtures."""
from app.policy.diff import categorize, compare, propose_rule_change

BASE = ("ELIGIBILITY\n\nApplicant must be at least 18 years old.\n\n"
        "Annual family income must not exceed Rs. 2,50,000.\n\n"
        "BENEFITS\n\nAssistance of Rs. 10,000 per annum.\n\n"
        "DOCUMENTS\n\nIncome certificate.\n\n"
        "HOW TO APPLY\n\nApply online on the portal before the last date 31/03/2026.")


def pages(text):
    return [{"page": 1, "text": text}]


def diff(new_text):
    return compare(pages(BASE), pages(new_text))


def test_no_change():
    assert diff(BASE) == []


def test_wording_only_change_ignored():
    assert diff(BASE.replace("Income certificate.", "income certificate")) == []


def test_income_limit_change_high_impact():
    ch = diff(BASE.replace("2,50,000", "3,00,000"))
    assert len(ch) == 1
    c = ch[0]
    assert c["change_type"] == "ELIGIBILITY" and c["impact_level"] == "HIGH"
    assert "2,50,000" in c["old_text"] and "3,00,000" in c["new_text"]
    assert c["old_source_ref"] == "p1" and "250,000 → 300,000" in c["summary"]


def test_age_limit_change():
    c = diff(BASE.replace("18 years", "21 years"))[0]
    assert c["change_type"] == "ELIGIBILITY" and c["impact_level"] == "HIGH"


def test_benefit_amount_change():
    c = diff(BASE.replace("10,000", "12,000"))[0]
    assert c["change_type"] == "BENEFIT" and c["impact_level"] == "HIGH"


def test_required_document_added():
    c = diff(BASE.replace("Income certificate.", "Income certificate.\n\nCaste certificate."))[0]
    assert c["change_type"] == "DOCUMENTS" and c["old_text"] is None and c["impact_level"] == "MEDIUM"


def test_application_date_change():
    c = diff(BASE.replace("31/03/2026", "30/06/2026"))[0]
    assert c["change_type"] in ("PROCESS", "DATES") and c["impact_level"] == "MEDIUM"


def test_categorize_hindi():
    assert categorize("आवेदक की आयु 18 वर्ष") == "ELIGIBILITY"


RULE = {"rule_version": 2, "logic": "AND", "conditions": [
    {"id": "age_min", "field": "age_years", "operator": "GTE", "value": 18},
    {"id": "income_limit", "field": "annual_family_income", "operator": "LTE", "value": 250000}]}


def test_proposes_rule_edit_for_changed_income():
    c = diff(BASE.replace("2,50,000", "3,00,000"))[0]
    p = propose_rule_change(c, RULE)
    assert p["edits"] == [{"condition_id": "income_limit", "field": "annual_family_income",
                           "old_value": 250000, "new_value": 300000}]
    assert p["rule_json"]["conditions"][0]["value"] == 18  # untouched
    assert RULE["conditions"][1]["value"] == 250000  # original not mutated


def test_proposes_rule_edit_for_changed_age():
    c = diff(BASE.replace("18 years", "21 years"))[0]
    assert propose_rule_change(c, RULE)["edits"][0]["new_value"] == 21


def test_no_proposal_for_benefit_change():
    c = diff(BASE.replace("10,000", "12,000"))[0]
    assert propose_rule_change(c, RULE) is None
