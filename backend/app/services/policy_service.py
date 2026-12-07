"""Human review and publishing of detected policy changes (spec §9.2 stages E–G)."""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import conflict, forbidden, not_found, validation
from app.models import DocumentVersion, PolicyChange, Scheme
from app.services import rule_service
from app.services.assessment_service import assess_user, users_to_reassess
from app.services.audit_service import audit


def _now():
    return datetime.now(timezone.utc)


def get(db: Session, change_id) -> PolicyChange:
    c = db.get(PolicyChange, change_id)
    if not c:
        raise not_found("Policy change")
    return c


def list_changes(db: Session, status: str | None, scheme_id, page: int, page_size: int):
    from sqlalchemy import func
    q = select(PolicyChange)
    if status:
        q = q.where(PolicyChange.status == status)
    if scheme_id:
        q = q.where(PolicyChange.scheme_id == scheme_id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(PolicyChange.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return list(rows), total


def review(db: Session, actor, change: PolicyChange, decision: str, notes: str | None,
           edited_rule_json: dict | None, effective_from: datetime | None) -> PolicyChange:
    if change.status != "PENDING_REVIEW":
        raise conflict("This change is not waiting for review.")
    if change.impact_level in ("HIGH", "UNKNOWN") and decision == "APPROVE" and actor.role != "ADMIN":
        raise forbidden()  # spec §2: content managers cannot approve high-impact changes
    if decision == "REJECT":
        if not notes:
            raise validation("Please give a reason for rejecting.", [{"field": "notes", "issue": "Required."}])
        change.status = "REJECTED"  # stays in history with its reason; active rules untouched
    else:
        if change.impact_level == "HIGH" and not notes:
            raise validation("High-impact changes need review notes.", [{"field": "notes", "issue": "Required."}])
        if edited_rule_json is not None:
            rule_service._validated(edited_rule_json)
            change.proposed_rule_change = {**(change.proposed_rule_change or {}), "rule_json": edited_rule_json,
                                           "edited_by_reviewer": True}
        change.status = "APPROVED"
        change.effective_from = effective_from
    change.reviewer_id, change.review_notes, change.reviewed_at = actor.id, notes, _now()
    audit(db, actor.id, f"POLICY_CHANGE_{change.status}", "policy_change", change.id,
          {"impact": change.impact_level, "notes": notes, "rule_edited": edited_rule_json is not None})
    db.commit()
    return change


def publish(db: Session, actor, change: PolicyChange) -> PolicyChange:
    if change.status != "APPROVED":
        raise conflict("Only approved changes can be published.")
    new_ver = db.get(DocumentVersion, change.new_version_id)
    if not new_ver or new_ver.approval_status != "APPROVED":
        raise conflict("Approve the new document version in the Document library before publishing this change.")
    now = _now()
    rule_json = (change.proposed_rule_change or {}).get("rule_json")
    if rule_json:
        if not change.scheme_id:
            raise conflict("This document is not linked to a scheme, so no rule can be published.")
        scheme = db.get(Scheme, change.scheme_id)
        rule = rule_service.create_draft(db, actor, scheme, rule_json,
                                         notes=f"From policy change {change.id}: {change.summary}",
                                         source_document_version_id=change.new_version_id, status="APPROVED",
                                         commit=False)
        rule.approved_by, rule.approved_at = change.reviewer_id, change.reviewed_at
        rule_service.publish(db, actor, rule, change.effective_from, commit=False)
        change.published_rule_id = rule.id
        change.status = rule.status  # ACTIVE or SCHEDULED
        change.reassessment_status = "REASSESSMENT_QUEUED"
    else:
        change.status = "ACTIVE"
        if change.scheme_id:
            db.get(Scheme, change.scheme_id).content_changed_at = now
    change.published_at = now
    audit(db, actor.id, "POLICY_CHANGE_PUBLISHED", "policy_change", change.id,
          {"rule_id": str(change.published_rule_id) if change.published_rule_id else None})
    db.commit()
    return change


def run_reassessment(db: Session, scheme_id, step) -> None:
    step("REASSESS")
    for user_id in users_to_reassess(db, scheme_id):
        assess_user(db, user_id, scheme_ids=[scheme_id])
    for c in db.scalars(select(PolicyChange).where(PolicyChange.scheme_id == scheme_id,
                                                   PolicyChange.reassessment_status == "REASSESSMENT_QUEUED")):
        c.reassessment_status = "COMPLETE"
    db.commit()


def change_out(c: PolicyChange, scheme_name: str | None = None) -> dict:
    iso = lambda d: d.isoformat() if d else None  # noqa: E731
    return {"id": str(c.id), "scheme_id": str(c.scheme_id) if c.scheme_id else None, "scheme_name": scheme_name,
            "old_document_version_id": str(c.old_version_id) if c.old_version_id else None,
            "new_document_version_id": str(c.new_version_id), "change_category": c.change_type,
            "summary": c.summary, "old_text": c.old_text, "new_text": c.new_text,
            "old_source_ref": c.old_source_ref, "new_source_ref": c.new_source_ref,
            "evidence_refs": c.evidence_refs, "impact_level": c.impact_level,
            "proposed_rule_change": c.proposed_rule_change, "review_status": c.status,
            "reviewer_id": str(c.reviewer_id) if c.reviewer_id else None, "review_notes": c.review_notes,
            "reviewed_at": iso(c.reviewed_at), "effective_from": iso(c.effective_from),
            "published_at": iso(c.published_at),
            "published_rule_id": str(c.published_rule_id) if c.published_rule_id else None,
            "reassessment_status": c.reassessment_status, "created_at": iso(c.created_at)}
