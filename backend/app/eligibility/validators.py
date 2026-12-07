"""Validate and normalise rule JSON before it can be saved or published (spec §5.5–5.7).

Rules are data, never code. Anything outside the small schema below is rejected.
"""
import copy
from typing import Any

from app.core import vocab
from app.eligibility.facts import FIELDS
from app.eligibility.operators import NUMERIC_OPS, OPERATORS

MAX_DEPTH = 4
CODE_DOMAINS = {
    "state_code": vocab.STATES, "location_type": vocab.LOCATION_TYPES, "occupation_code": vocab.OCCUPATIONS,
    "education_level": vocab.EDUCATION_LEVELS, "social_category": vocab.SOCIAL_CATEGORIES,
    "disability_status": vocab.DISABILITY, "gender": vocab.GENDERS, "landholding_band": vocab.LANDHOLDING_BANDS,
    "farmer_type": vocab.FARMER_TYPES,
}
_LEAF_KEYS = {"id", "field", "operator", "value", "mandatory", "source_ref", "label", "applies_if"}
_GROUP_KEYS = {"id", "logic", "conditions", "mandatory", "label", "rule_version", "source_ref"}


class RuleValidationError(ValueError):
    def __init__(self, errors: list[dict]):
        self.errors = errors
        super().__init__("; ".join(f"{e['path']}: {e['issue']}" for e in errors))


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _check_value(field: str, op: str, value: Any, path: str, errors: list) -> None:
    kind = FIELDS[field][0]
    if op == "EXISTS":
        if value is not True:
            errors.append({"path": path, "issue": "EXISTS only supports value true"})
        return
    if kind == "number":
        if op not in NUMERIC_OPS | {"EQ", "NEQ"}:
            errors.append({"path": path, "issue": f"{op} is not allowed for numeric field {field}"})
        elif op == "BETWEEN":
            if not (isinstance(value, list) and len(value) == 2 and all(map(_is_num, value)) and value[0] <= value[1]):
                errors.append({"path": path, "issue": "BETWEEN needs [low, high] numbers with low <= high"})
        elif not _is_num(value):
            errors.append({"path": path, "issue": f"{field} needs a numeric value"})
        return
    # code field
    if op in NUMERIC_OPS:
        errors.append({"path": path, "issue": f"{op} is not allowed for code field {field}"})
        return
    values = value if op in ("IN", "NOT_IN") else [value]
    if op in ("IN", "NOT_IN") and not (isinstance(value, list) and value):
        errors.append({"path": path, "issue": f"{op} needs a non-empty list"})
        return
    domain = CODE_DOMAINS.get(field)
    for v in values:
        if not isinstance(v, str):
            errors.append({"path": path, "issue": "code values must be strings"})
        elif domain is not None and v not in domain:
            errors.append({"path": path, "issue": f"'{v}' is not a known code for {field}"})


def _walk(node: Any, path: str, depth: int, errors: list, ids: set) -> None:
    if not isinstance(node, dict):
        errors.append({"path": path, "issue": "must be an object"})
        return
    if "mandatory" in node and not isinstance(node["mandatory"], bool):
        errors.append({"path": path, "issue": "mandatory must be true or false"})
    node.setdefault("mandatory", True)
    node.setdefault("id", path.replace("conditions", "c").replace("[", "").replace("]", "").replace(".", "_") or "root")
    if node["id"] in ids:
        errors.append({"path": path, "issue": f"duplicate id '{node['id']}'"})
    ids.add(node["id"])

    if "logic" in node or "conditions" in node:
        if depth > MAX_DEPTH:
            errors.append({"path": path, "issue": f"nesting deeper than {MAX_DEPTH} levels"})
            return
        extra = set(node) - _GROUP_KEYS
        if extra:
            errors.append({"path": path, "issue": f"unknown keys {sorted(extra)}"})
        if node.get("logic") not in ("AND", "OR"):
            errors.append({"path": path, "issue": "logic must be AND or OR"})
        conds = node.get("conditions")
        if not isinstance(conds, list) or not conds:
            errors.append({"path": path, "issue": "conditions must be a non-empty list"})
            return
        for i, child in enumerate(conds):
            _walk(child, f"{path}.conditions[{i}]" if path else f"conditions[{i}]", depth + 1, errors, ids)
        return

    extra = set(node) - _LEAF_KEYS
    if extra:
        errors.append({"path": path, "issue": f"unknown keys {sorted(extra)}"})
    field, op = node.get("field"), node.get("operator")
    if field not in FIELDS:
        errors.append({"path": path, "issue": f"unknown field '{field}'"})
        return
    if op not in OPERATORS:
        errors.append({"path": path, "issue": f"unknown operator '{op}'"})
        return
    if "value" not in node:
        errors.append({"path": path, "issue": "value is required"})
        return
    _check_value(field, op, node["value"], path, errors)
    if "applies_if" in node:
        _walk(node["applies_if"], f"{path}.applies_if", depth + 1, errors, ids)


def validate_rule(rule: Any) -> dict:
    """Return a normalised deep copy or raise RuleValidationError."""
    if not isinstance(rule, dict):
        raise RuleValidationError([{"path": "", "issue": "rule must be a JSON object"}])
    rule = copy.deepcopy(rule)
    rule.setdefault("logic", "AND")
    errors: list[dict] = []
    _walk(rule, "", 1, errors, set())
    if not errors and not any(c.get("mandatory", True) for c in rule.get("conditions", [])):
        errors.append({"path": "", "issue": "at least one top-level condition must be mandatory"})
    if errors:
        raise RuleValidationError(errors)
    return rule
