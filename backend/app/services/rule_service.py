"""Versioned eligibility rules with a human approval gate (spec §5, §9.4)."""
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import conflict, not_found, validation
from app.eligibility.evaluator import assess
from app.eligibility.validators import RuleValidationError, validate_rule
from app.models import Scheme, SchemeRule
from app.services import job_service
from app.services.audit_service import audit


def _validated(rule_json: dict) -> dict:
    try:
        return validate_rule(rule_json)
    except RuleValidationError as e:
        raise validation("The rule is not valid.", [{"field": x["path"] or "rule_json", "issue": x["issue"]}
                                                     for x in e.errors])


def next_version(db: Session, scheme_id) -> int:
    return (db.scalar(select(func.max(SchemeRule.version)).where(SchemeRule.scheme_id == scheme_id)) or 0) + 1


def create_draft(db: Session, actor, scheme: Scheme, rule_json: dict, notes: str | None,
                 source_document_version_id=None, status: str = "DRAFT", commit: bool = True) -> SchemeRule:
    version = next_version(db, scheme.id)
    rule_json = _validated({**rule_json, "rule_version": version})
    rule = SchemeRule(scheme_id=scheme.id, version=version, rule_json=rule_json, status=status, notes=notes,
                      source_document_version_id=source_document_version_id, created_by=actor.id if actor else None)
    db.add(rule)
    db.flush()
    audit(db, actor.id if actor else None, "RULE_DRAFTED", "scheme_rule", rule.id,
          {"scheme_id": str(scheme.id), "version": version})
    if commit:
        db.commit()
    return rule


def get(db: Session, rule_id) -> SchemeRule:
    rule = db.get(SchemeRule, rule_id)
    if not rule:
        raise not_found("Rule")
    return rule


def edit_draft(db: Session, actor, rule: SchemeRule, rule_json: dict, notes: str | None) -> SchemeRule:
    if rule.status not in ("DRAFT", "PENDING_REVIEW"):
        raise conflict("Only draft rules can be edited. Create a new version instead.")
    rule.rule_json = _validated({**rule_json, "rule_version": rule.version})
    rule.notes = notes
    rule.status = "DRAFT"  # an edit sends it back for review
    audit(db, actor.id, "RULE_EDITED", "scheme_rule", rule.id)
    db.commit()
    return rule


def submit(db: Session, actor, rule: SchemeRule) -> SchemeRule:
    if rule.status != "DRAFT":
        raise conflict("Only draft rules can be submitted for review.")
    rule.status = "PENDING_REVIEW"
    audit(db, actor.id, "RULE_SUBMITTED", "scheme_rule", rule.id)
    db.commit()
    return rule


def review(db: Session, actor, rule: SchemeRule, decision: str, notes: str | None) -> SchemeRule:
    if rule.status != "PENDING_REVIEW":
        raise conflict("This rule is not waiting for review.")
    rule.status = "APPROVED" if decision == "APPROVE" else "REJECTED"
    rule.notes = "\n".join(filter(None, [rule.notes, f"Review: {notes}" if notes else None])) or None
    if decision == "APPROVE":
        rule.approved_by, rule.approved_at = actor.id, datetime.now(timezone.utc)
    audit(db, actor.id, f"RULE_{rule.status}", "scheme_rule", rule.id, {"notes": notes})
    db.commit()
    return rule


def publish(db: Session, actor, rule: SchemeRule, effective_from: datetime | None, commit: bool = True) -> SchemeRule:
    """Approved -> ACTIVE (now) or SCHEDULED (future). Old versions are kept, never edited."""
    if rule.status != "APPROVED":
        raise conflict("Only approved rules can be published.")
    now = datetime.now(timezone.utc)
    effective_from = effective_from or now
    if effective_from.tzinfo is None:
        effective_from = effective_from.replace(tzinfo=timezone.utc)
    rule.effective_from = effective_from
    if effective_from <= now:
        for old in db.scalars(select(SchemeRule).where(SchemeRule.scheme_id == rule.scheme_id,
                                                       SchemeRule.status.in_(("ACTIVE", "SCHEDULED")),
                                                       SchemeRule.id != rule.id)):
            if old.version < rule.version:
                old.status, old.effective_to = "SUPERSEDED", now
        rule.status = "ACTIVE"
    else:
        rule.status = "SCHEDULED"
    scheme = db.get(Scheme, rule.scheme_id)
    scheme.content_changed_at = now
    audit(db, actor.id, "RULE_PUBLISHED", "scheme_rule", rule.id,
          {"version": rule.version, "effective_from": effective_from.isoformat(), "status": rule.status})
    job_service.enqueue(db, "REASSESS", {"scheme_id": str(rule.scheme_id)}, commit=False)
    if commit:
        db.commit()
    return rule


def test_rule(rule_json: dict, profiles: list[dict]) -> list[dict]:
    rule_json = _validated(rule_json)
    out = []
    for i, p in enumerate(profiles):
        r = assess(p, rule_json)
        out.append({"index": i, "status": r["status"], "summary": r["summary"], "conditions": r["conditions"],
                    "missing_fields": r["missing_fields"]})
    return out
