import uuid
from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import bad_request, not_found
from app.core.permissions import require_admin, require_staff
from app.core.responses import ok, paginated
from app.db.session import get_db
from app.models import AuditLog, Document, DocumentVersion, IngestionJob, PolicyChange, Scheme, SchemeRule, User
from app.schemas.auth import RoleUpdateIn, user_out
from app.services import policy_service
from app.services.audit_service import audit

router = APIRouter(prefix="/admin", tags=["admin-policy"])


class ChangeReviewIn(BaseModel):
    decision: str = Field(pattern="^(APPROVE|REJECT)$")
    notes: str | None = Field(default=None, max_length=2000)
    rule_json: dict | None = None  # reviewer-edited rule (spec §9.4)
    effective_from: datetime | None = None


def _scheme_names(db: Session) -> dict:
    return {s.id: s.name for s in db.scalars(select(Scheme))}


@router.get("/policy-changes")
def list_changes(status: str | None = None, scheme_id: uuid.UUID | None = None,
                 page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                 _: User = Depends(require_staff), db: Session = Depends(get_db)):
    rows, total = policy_service.list_changes(db, status, scheme_id, page, page_size)
    names = _scheme_names(db)
    return paginated([policy_service.change_out(c, names.get(c.scheme_id)) for c in rows], page, page_size, total)


@router.get("/policy-changes/{change_id}")
def get_change(change_id: uuid.UUID, _: User = Depends(require_staff), db: Session = Depends(get_db)):
    c = policy_service.get(db, change_id)
    out = policy_service.change_out(c, _scheme_names(db).get(c.scheme_id))
    for key, vid in (("old_version", c.old_version_id), ("new_version", c.new_version_id)):
        v = db.get(DocumentVersion, vid) if vid else None
        out[key] = {"id": str(v.id), "version_label": v.version_label, "approval_status": v.approval_status,
                    "publication_date": v.publication_date.isoformat() if v.publication_date else None} if v else None
    from app.services.assessment_service import active_rule
    rule = active_rule(db, c.scheme_id) if c.scheme_id else None
    out["active_rule"] = {"version": rule.version, "rule_json": rule.rule_json} if rule else None
    return ok(out)


@router.post("/policy-changes/{change_id}/review")
def review_change(change_id: uuid.UUID, body: ChangeReviewIn, actor: User = Depends(require_staff),
                  db: Session = Depends(get_db)):
    c = policy_service.get(db, change_id)
    c = policy_service.review(db, actor, c, body.decision, body.notes, body.rule_json, body.effective_from)
    return ok(policy_service.change_out(c))


@router.post("/policy-changes/{change_id}/publish")
def publish_change(change_id: uuid.UUID, actor: User = Depends(require_admin), db: Session = Depends(get_db)):
    c = policy_service.publish(db, actor, policy_service.get(db, change_id))
    return ok(policy_service.change_out(c))


@router.get("/audit-logs")
def audit_logs(actor_id: uuid.UUID | None = None, action: str | None = None, target_type: str | None = None,
               target_id: str | None = None, date_from: date | None = None, date_to: date | None = None,
               page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
               _: User = Depends(require_admin), db: Session = Depends(get_db)):
    q = select(AuditLog)
    if actor_id:
        q = q.where(AuditLog.actor_id == actor_id)
    if action:
        q = q.where(AuditLog.action == action)
    if target_type:
        q = q.where(AuditLog.target_type == target_type)
    if target_id:
        q = q.where(AuditLog.target_id == target_id)
    if date_from:
        q = q.where(AuditLog.created_at >= datetime.combine(date_from, time.min, timezone.utc))
    if date_to:
        q = q.where(AuditLog.created_at <= datetime.combine(date_to, time.max, timezone.utc))
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    emails = {u.id: u.email for u in db.scalars(select(User).where(User.id.in_({r.actor_id for r in rows if r.actor_id})))}
    items = [{"id": str(r.id), "actor_id": str(r.actor_id) if r.actor_id else None,
              "actor_email": emails.get(r.actor_id), "action": r.action, "target_type": r.target_type,
              "target_id": r.target_id, "metadata": r.metadata_json, "created_at": r.created_at.isoformat()}
             for r in rows]
    actions = sorted(db.scalars(select(AuditLog.action).distinct()))
    return ok({"items": items, "page": page, "page_size": page_size, "total": total, "actions": actions})


@router.get("/overview")
def overview(_: User = Depends(require_staff), db: Session = Depends(get_db)):
    count = lambda q: db.scalar(select(func.count()).select_from(q.subquery())) or 0  # noqa: E731
    recent = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(8)).all()
    return ok({
        "schemes": {s: count(select(Scheme.id).where(Scheme.status == s)) for s in ("ACTIVE", "DRAFT", "ARCHIVED")},
        "active_documents": count(select(Document.id).where(Document.status == "ACTIVE",
                                                            Document.current_version_id.is_not(None))),
        "pending_reviews": {
            "document_versions": count(select(DocumentVersion.id).where(
                DocumentVersion.extraction_status == "NEEDS_REVIEW", DocumentVersion.approval_status == "PENDING")),
            "policy_changes": count(select(PolicyChange.id).where(PolicyChange.status == "PENDING_REVIEW")),
            "rules": count(select(SchemeRule.id).where(SchemeRule.status == "PENDING_REVIEW")),
        },
        "failed_jobs": count(select(IngestionJob.id).where(IngestionJob.status == "FAILED")),
        "running_jobs": count(select(IngestionJob.id).where(IngestionJob.status.in_(("QUEUED", "PROCESSING")))),
        "users": count(select(User.id)),
        "recent_actions": [{"action": r.action, "target_type": r.target_type, "target_id": r.target_id,
                            "created_at": r.created_at.isoformat()} for r in recent],
    })


@router.get("/users")
def list_users(q: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
               _: User = Depends(require_admin), db: Session = Depends(get_db)):
    stmt = select(User)
    if q:
        stmt = stmt.where(User.email.ilike(f"%{q}%") | User.display_name.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
    return paginated([user_out(u) for u in rows], page, page_size, total)


@router.patch("/users/{user_id}/role")
def set_role(user_id: uuid.UUID, body: RoleUpdateIn, actor: User = Depends(require_admin),
             db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u:
        raise not_found("User")
    if u.id == actor.id and body.role != "ADMIN":
        raise bad_request("You cannot remove your own admin role.")
    old, u.role = u.role, body.role
    audit(db, actor.id, "ROLE_CHANGED", "user", u.id, {"from": old, "to": body.role})
    db.commit()
    return ok(user_out(u))
