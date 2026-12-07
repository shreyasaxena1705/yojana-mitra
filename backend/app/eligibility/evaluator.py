"""Deterministic eligibility evaluator (spec §5). No LLM is involved anywhere here.

Decision order for the overall result:
  1. any mandatory FAIL          -> NOT_ELIGIBLE
  2. else any mandatory UNKNOWN  -> MORE_INFORMATION_REQUIRED
  3. else                        -> POTENTIALLY_ELIGIBLE
Optional conditions (mandatory: false) are reported but never change the result.
"""
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any

from app.core import vocab
from app.eligibility.facts import FIELDS, MISSING, PROFILE_FIELD_FOR, Range, build_facts
from app.eligibility.operators import FAIL, NOT_APPLICABLE, PASS, UNKNOWN, evaluate_operator
from app.eligibility.validators import validate_rule

POTENTIALLY_ELIGIBLE = "POTENTIALLY_ELIGIBLE"
MORE_INFORMATION_REQUIRED = "MORE_INFORMATION_REQUIRED"
NOT_ELIGIBLE = "NOT_ELIGIBLE"

_LABEL_DOMAINS = {"state_code": vocab.STATES, "occupation_code": vocab.OCCUPATIONS,
                  "education_level": vocab.EDUCATION_LEVELS, "location_type": vocab.LOCATION_TYPES,
                  "social_category": vocab.SOCIAL_CATEGORIES, "gender": vocab.GENDERS,
                  "landholding_band": vocab.LANDHOLDING_BANDS, "farmer_type": vocab.FARMER_TYPES,
                  "disability_status": vocab.DISABILITY}
_LABEL_DOMAINS_HI = {"state_code": vocab.STATES_HI, "occupation_code": vocab.OCCUPATIONS_HI,
                     "education_level": vocab.EDUCATION_LEVELS_HI, "location_type": vocab.LOCATION_TYPES_HI,
                     "social_category": vocab.SOCIAL_CATEGORIES_HI, "gender": vocab.GENDERS_HI,
                     "landholding_band": vocab.LANDHOLDING_BANDS_HI, "farmer_type": vocab.FARMER_TYPES_HI,
                     "disability_status": vocab.DISABILITY_HI}
_OP_WORDS = {"EQ": "must be", "NEQ": "must not be", "GT": "must be more than", "GTE": "must be at least",
             "LT": "must be less than", "LTE": "must be at most", "IN": "must be one of",
             "NOT_IN": "must not be one of", "BETWEEN": "must be between", "EXISTS": "must be provided"}
_FIELDS_HI = {
    "age_years": "आयु", "annual_family_income": "वार्षिक पारिवारिक आय", "state_code": "राज्य",
    "district_code": "ज़िला", "location_type": "क्षेत्र प्रकार (ग्रामीण/शहरी)", "occupation_code": "व्यवसाय",
    "education_level": "शिक्षा स्तर", "social_category": "सामाजिक वर्ग", "disability_status": "दिव्यांगता स्थिति",
    "gender": "लिंग", "landholding_band": "भूमि धारण", "farmer_type": "किसान प्रकार",
}


@dataclass
class NodeResult:
    outcome: str
    missing: set[str] = field(default_factory=set)


def _fmt_value(fld: str, value: Any, lang: str = "en") -> str:
    domain = (_LABEL_DOMAINS_HI if lang == "hi" else _LABEL_DOMAINS).get(fld, {})
    if isinstance(value, list):
        if fld in ("age_years", "annual_family_income") and len(value) == 2:
            if lang == "hi":
                return f"{_fmt_value(fld, value[0], lang)} से {_fmt_value(fld, value[1], lang)} के बीच"
            return f"{_fmt_value(fld, value[0], lang)} and {_fmt_value(fld, value[1], lang)}"
        return ", ".join(domain.get(v, str(v)) for v in value)
    if fld == "annual_family_income" and isinstance(value, (int, float)):
        return f"₹{int(value):,}"
    if fld == "age_years" and isinstance(value, (int, float)):
        return f"{int(value)} वर्ष" if lang == "hi" else f"{int(value)} years"
    return domain.get(value, str(value))


def _describe(cond: dict, lang: str = "en", state_scope: list[str] | None = None) -> str:
    if cond.get("id") == "scheme_state_scope" and state_scope:
        states = _LABEL_DOMAINS_HI["state_code"] if lang == "hi" else _LABEL_DOMAINS["state_code"]
        names = ", ".join(states.get(s, s) for s in state_scope)
        return f"योजना इन राज्यों में उपलब्ध है: {names}" if lang == "hi" else f"Scheme is available in: {names}"
    if lang != "hi" and cond.get("label"):
        return cond["label"]
    fld = cond["field"]
    op = cond["operator"]
    if lang == "hi":
        label = _FIELDS_HI.get(fld, FIELDS[fld][1])
        if op == "EXISTS":
            return f"{label} देना आवश्यक है"
        val = _fmt_value(fld, cond["value"], "hi")
        templates = {
            "EQ": f"{label} {val} होना चाहिए",
            "NEQ": f"{label} {val} नहीं होना चाहिए",
            "GT": f"{label} {val} से अधिक होना चाहिए",
            "GTE": f"{label} कम से कम {val} होना चाहिए",
            "LT": f"{label} {val} से कम होना चाहिए",
            "LTE": f"{label} अधिकतम {val} होना चाहिए",
            "IN": f"{label} इनमें से एक होना चाहिए: {val}",
            "NOT_IN": f"{label} इनमें से कोई नहीं होना चाहिए: {val}",
            "BETWEEN": f"{label} {val} होना चाहिए",
        }
        return templates[op]
    label = FIELDS[fld][1].capitalize()
    if op == "EXISTS":
        return f"{label} must be provided"
    return f"{label} {_OP_WORDS[op]} {_fmt_value(fld, cond['value'], 'en')}"


def _message(cond: dict, outcome: str, fact: Any, lang: str = "en", state_scope: list[str] | None = None) -> str:
    fld = cond["field"]
    req = _describe(cond, lang, state_scope)
    if lang == "hi":
        label = _FIELDS_HI.get(fld, FIELDS[fld][1])
        if outcome == PASS:
            return f"मेल खाता है: {req}।"
        if outcome == NOT_APPLICABLE:
            return f"आपकी प्रोफ़ाइल पर लागू नहीं होता: {req}।"
        if outcome == FAIL:
            return f"मेल नहीं खाता: {req}।"
        if fact is MISSING:
            return f"आपकी {label} दर्ज नहीं की गई है। शर्त: {req}।"
        if isinstance(fact, Range):
            return f"आपकी {label} की सीमा इसकी जांच के लिए पर्याप्त सटीक नहीं है। शर्त: {req}।"
        return f"आपकी {label} की जांच नहीं हो सकी। शर्त: {req}।"
    label = FIELDS[fld][1]
    if outcome == PASS:
        return f"Matches: {req}."
    if outcome == NOT_APPLICABLE:
        return f"Does not apply to your profile: {req}."
    if outcome == FAIL:
        return f"Does not match: {req}."
    if fact is MISSING:
        return f"Your {label} was not provided. Requirement: {req}."
    if isinstance(fact, Range):
        return f"Your {label} range is not precise enough to check this. Requirement: {req}."
    return f"Could not check your {label}. Requirement: {req}."


def _combine(logic: str, results: list[NodeResult]) -> NodeResult:
    relevant = [r for r in results if r.outcome != NOT_APPLICABLE]
    if not relevant:
        return NodeResult(NOT_APPLICABLE)
    outcomes = {r.outcome for r in relevant}
    unknown_missing = set().union(*(r.missing for r in relevant if r.outcome == UNKNOWN))
    if logic == "AND":
        if FAIL in outcomes:
            return NodeResult(FAIL)
        if UNKNOWN in outcomes:
            return NodeResult(UNKNOWN, unknown_missing)
        return NodeResult(PASS)
    # OR
    if PASS in outcomes:
        return NodeResult(PASS)
    if UNKNOWN in outcomes:
        return NodeResult(UNKNOWN, unknown_missing)
    return NodeResult(FAIL)


class _Run:
    def __init__(self, facts: dict, lang: str = "en"):
        self.facts = facts
        self.lang = lang
        self.records: list[dict] = []

    def node(self, node: dict, parent_mandatory: bool, record: bool = True) -> NodeResult:
        mandatory = parent_mandatory and node.get("mandatory", True)
        if "conditions" in node:
            children = [self.node(c, mandatory, record) for c in node["conditions"]]
            # only mandatory children decide the group's outcome
            deciding = [r for c, r in zip(node["conditions"], children) if c.get("mandatory", True)]
            if not deciding:
                return NodeResult(NOT_APPLICABLE)
            return _combine(node.get("logic", "AND"), deciding)
        return self.leaf(node, mandatory, record)

    def leaf(self, cond: dict, mandatory: bool, record: bool) -> NodeResult:
        fld = cond["field"]
        fact = self.facts.get(fld, MISSING)
        if "applies_if" in cond:
            gate = self.node(cond["applies_if"], True, record=False)
            if gate.outcome in (FAIL, NOT_APPLICABLE):
                result = NodeResult(NOT_APPLICABLE)
                self._record(cond, result, fact, mandatory, record)
                return result
            if gate.outcome == UNKNOWN:
                result = NodeResult(UNKNOWN, gate.missing)
                self._record(cond, result, fact, mandatory, record)
                return result
        outcome = evaluate_operator(cond["operator"], fact, cond["value"])
        missing = {PROFILE_FIELD_FOR.get(fld, fld)} if outcome == UNKNOWN else set()
        result = NodeResult(outcome, missing)
        self._record(cond, result, fact, mandatory, record)
        return result

    def _record(self, cond: dict, res: NodeResult, fact: Any, mandatory: bool, record: bool) -> None:
        if not record:
            return
        self.records.append({
            "id": cond["id"], "field": cond["field"], "requirement": _describe(cond, self.lang), "outcome": res.outcome,
            "mandatory": mandatory, "message": _message(cond, res.outcome, fact, self.lang),
            "source_ref": cond.get("source_ref"),
        })


_MISSING_LABELS = {"date_of_birth": "date of birth", "annual_family_income_band": "annual family income",
                   "state_code": "state", "district_code": "district", "occupation_code": "occupation",
                   "location_type": "rural or urban area", "landholding_band": "landholding"}
_MISSING_LABELS_HI = {"date_of_birth": "जन्म तिथि", "annual_family_income_band": "वार्षिक पारिवारिक आय",
                      "state_code": "राज्य", "district_code": "ज़िला", "occupation_code": "व्यवसाय",
                      "location_type": "ग्रामीण या शहरी क्षेत्र", "landholding_band": "भूमि धारण",
                      "gender": "लिंग", "education_level": "शिक्षा स्तर", "social_category": "सामाजिक वर्ग",
                      "disability_status": "दिव्यांगता स्थिति", "farmer_type": "किसान प्रकार"}


def _summary(status: str, records: list[dict], missing: list[str], lang: str = "en") -> str:
    if lang == "hi":
        if status == POTENTIALLY_ELIGIBLE:
            return "आपकी प्रोफ़ाइल उन सभी आवश्यक शर्तों से मेल खाती है जिनकी हम जांच कर सके।"
        if status == NOT_ELIGIBLE:
            failed = [r["requirement"] for r in records if r["outcome"] == FAIL and r["mandatory"]]
            return "आपकी प्रोफ़ाइल वर्तमान में इन शर्तों से मेल नहीं खाती: " + "; ".join(failed[:3]) + "।"
        nice = [_MISSING_LABELS_HI.get(m, _FIELDS_HI.get(m, m.replace("_", " "))) for m in missing]
        return "इस योजना की जांच के लिए हमें और जानकारी चाहिए: " + ", ".join(nice) + "।"
    if status == POTENTIALLY_ELIGIBLE:
        return "Your profile matches all the required conditions we could check."
    if status == NOT_ELIGIBLE:
        failed = [r["requirement"] for r in records if r["outcome"] == FAIL and r["mandatory"]]
        return "Your profile does not currently match: " + "; ".join(failed[:3]) + "."
    nice = [_MISSING_LABELS.get(m, m.replace("_", " ")) for m in missing]
    return "We need more information to check this scheme: " + ", ".join(nice) + "."


def _cond_map(rule_json: dict | None) -> dict[str, dict]:
    out: dict[str, dict] = {}
    if not rule_json:
        return out

    def walk(n: dict) -> None:
        if "conditions" in n:
            for c in n.get("conditions", []):
                walk(c)
        elif n.get("id"):
            out[n["id"]] = n
    walk(rule_json)
    return out


def localize_explanation(explanation: dict, lang: str = "en", rule_json: dict | None = None,
                         state_scope: list[str] | None = None) -> dict:
    """Re-render a stored explanation snapshot in the requested language without altering outcomes."""
    if lang != "hi" or not explanation:
        return explanation
    conds = _cond_map(rule_json)
    new_records: list[dict] = []
    for rec in explanation.get("conditions", []):
        cid = rec.get("id")
        cond = conds.get(cid)
        if cid == "scheme_state_scope" and state_scope and not cond:
            cond = {"id": "scheme_state_scope", "field": "state_code", "operator": "IN", "value": list(state_scope)}
        if not cond:
            new_records.append(rec)
            continue
        is_range = "range" in (rec.get("message") or "").lower() or "सीमा" in (rec.get("message") or "")
        fact_hint = Range(0, 0) if is_range else MISSING
        scope = state_scope if cid == "scheme_state_scope" else None
        new_records.append({
            **rec,
            "requirement": _describe(cond, "hi", scope),
            "message": _message(cond, rec["outcome"], fact_hint, "hi", scope),
        })
    return {
        **explanation,
        "conditions": new_records,
        "summary": _summary(explanation["status"], new_records, explanation.get("missing_fields", []), "hi"),
    }


def collect_source_refs(rule: dict) -> list[str]:
    refs: list[str] = []

    def walk(n: dict) -> None:
        if n.get("source_ref") and n["source_ref"] not in refs:
            refs.append(n["source_ref"])
        for c in n.get("conditions", []):
            walk(c)
        if "applies_if" in n:
            walk(n["applies_if"])
    walk(rule)
    return refs


def assess(profile: dict, rule_json: dict, *, scheme_id: str = "", profile_version: int | None = None,
           rule_version: int | None = None, today: date | None = None, now: datetime | None = None,
           lang: str = "en") -> dict:
    """Assess one profile against one published rule set. Pure and reproducible."""
    rule = validate_rule(rule_json)
    now = now or datetime.now(timezone.utc)
    today = today or now.date()
    run = _Run(build_facts(profile, today), lang=lang)
    top = run.node(rule, True)

    if top.outcome == FAIL:
        status = NOT_ELIGIBLE
    elif top.outcome == UNKNOWN:
        status = MORE_INFORMATION_REQUIRED
    else:  # PASS or every mandatory condition NOT_APPLICABLE
        status = POTENTIALLY_ELIGIBLE

    missing = sorted(top.missing) if status == MORE_INFORMATION_REQUIRED else []
    return {
        "scheme_id": scheme_id,
        "status": status,
        "summary": _summary(status, run.records, missing, lang=lang),
        "profile_version": profile_version,
        "rule_version": rule_version if rule_version is not None else rule.get("rule_version"),
        "conditions": run.records,
        "missing_fields": missing,
        "source_refs": collect_source_refs(rule),
        "assessed_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
