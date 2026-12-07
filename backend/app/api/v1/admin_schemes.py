import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import require_admin, require_staff
from app.core.responses import ok, paginated
from app.db.session import get_db
from app.models import Scheme, SchemeRule, User
from app.schemas.scheme import (RuleIn, RuleReviewIn, RuleTestIn, SchemeIn, SchemeUpdate, rule_out,
                                scheme_card, scheme_out)
from app.services import assessment_service, rule_service, scheme_service

router = APIRouter(prefix="/admin", tags=["admin-schemes"])


@router.get("/schemes")
def list_all(q: str | None = None, category: str | None = None, status: str | None = None,
             page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), sort: str = "updated",
             _: User = Depends(require_staff), db: Session = Depends(get_db)):
    statuses = (status,) if status else ("DRAFT", "ACTIVE", "ARCHIVED")
    items, total = scheme_service.list_schemes(db, page=page, page_size=page_size, sort=sort, q=q,
                                               category=category, state=None, department=None,
                                               government_level=None, statuses=statuses)
    out = []
    for s in items:
        card = scheme_card(s)
        rule = assessment_service.active_rule(db, s.id)
        card["active_rule_version"] = rule.version if rule else None
        out.append(card)
    return paginated(out, page, page_size, total)


@router.post("/schemes", status_code=201)
def create(body: SchemeIn, actor: User = Depends(require_admin), db: Session = Depends(get_db)):
    return ok(scheme_out(scheme_service.create(db, actor, body)))


@router.get("/schemes/{scheme_id}")
def get(scheme_id: uuid.UUID, _: User = Depends(require_staff), db: Session = Depends(get_db)):
    s = scheme_service.get_any(db, scheme_id)
    data = scheme_out(s)
    data["sources"] = scheme_service.approved_sources(db, s.id)
    data["rules"] = [rule_out(r) for r in sorted(s.rules, key=lambda r: -r.version)]
    return ok(data)


@router.patch("/schemes/{scheme_id}")
def update(scheme_id: uuid.UUID, body: SchemeUpdate, actor: User = Depends(require_admin),
           db: Session = Depends(get_db)):
    s = scheme_service.get_any(db, scheme_id)
    return ok(scheme_out(scheme_service.update(db, actor, s, body)))


@router.post("/schemes/{scheme_id}/rules", status_code=201)
def create_rule(scheme_id: uuid.UUID, body: RuleIn, actor: User = Depends(require_staff),
                db: Session = Depends(get_db)):
    s = scheme_service.get_any(db, scheme_id)
    src = uuid.UUID(body.source_document_version_id) if body.source_document_version_id else None
    return ok(rule_out(rule_service.create_draft(db, actor, s, body.rule_json, body.notes, src)))


@router.put("/rules/{rule_id}")
def edit_rule(rule_id: uuid.UUID, body: RuleIn, actor: User = Depends(require_staff), db: Session = Depends(get_db)):
    return ok(rule_out(rule_service.edit_draft(db, actor, rule_service.get(db, rule_id), body.rule_json, body.notes)))


@router.post("/rules/{rule_id}/submit")
def submit_rule(rule_id: uuid.UUID, actor: User = Depends(require_staff), db: Session = Depends(get_db)):
    return ok(rule_out(rule_service.submit(db, actor, rule_service.get(db, rule_id))))


@router.post("/rules/{rule_id}/review")
def review_rule(rule_id: uuid.UUID, body: RuleReviewIn, actor: User = Depends(require_admin),
                db: Session = Depends(get_db)):
    return ok(rule_out(rule_service.review(db, actor, rule_service.get(db, rule_id), body.decision, body.notes)))


@router.post("/rules/{rule_id}/publish")
def publish_rule(rule_id: uuid.UUID, body: RuleReviewIn | None = None, actor: User = Depends(require_admin),
                 db: Session = Depends(get_db)):
    rule = rule_service.publish(db, actor, rule_service.get(db, rule_id), body.effective_from if body else None)
    return ok(rule_out(rule))


@router.post("/rules/test")
def test_rule(body: RuleTestIn, _: User = Depends(require_staff)):
    return ok({"results": rule_service.test_rule(body.rule_json, body.profiles)})


@router.get("/rules")
def list_rules(status: str | None = None, _: User = Depends(require_staff), db: Session = Depends(get_db)):
    q = select(SchemeRule)
    if status:
        q = q.where(SchemeRule.status == status)
    rows = db.scalars(q.order_by(SchemeRule.created_at.desc()).limit(200)).all()
    names = {s.id: s.name for s in db.scalars(select(Scheme).where(Scheme.id.in_({r.scheme_id for r in rows})))}
    return ok({"items": [{**rule_out(r), "scheme_name": names.get(r.scheme_id)} for r in rows]})
