import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.errors import bad_request
from app.core.i18n import request_lang
from app.core.permissions import get_optional_user
from app.core.responses import ok, paginated
from app.db.session import get_db
from app.models import User
from app.schemas.scheme import scheme_card, scheme_out
from app.services import assessment_service, scheme_service

router = APIRouter(prefix="/schemes", tags=["schemes"])
STATUSES = ("POTENTIALLY_ELIGIBLE", "MORE_INFORMATION_REQUIRED", "NOT_ELIGIBLE")


@router.get("")
def list_schemes(
    request: Request,
    q: str | None = Query(None, max_length=100), category: str | None = None, state: str | None = None,
    department: str | None = Query(None, max_length=100), government_level: str | None = None,
    assessment_status: str | None = None, saved_only: bool = False, sort: str = "name",
    page: int = Query(1, ge=1), page_size: int = Query(12, ge=1, le=50), lang: str | None = None,
    user: User | None = Depends(get_optional_user), db: Session = Depends(get_db),
):
    resolved_lang = request_lang(request, lang, user)
    latest, saved = {}, set()
    if user:
        latest = assessment_service.latest_by_scheme(db, user.id)
        saved = scheme_service.saved_ids(db, user.id)
    scheme_ids = None
    if assessment_status:
        if assessment_status not in STATUSES:
            raise bad_request("Unknown assessment status.")
        scheme_ids = [sid for sid, a in latest.items() if a.result == assessment_status]
    if saved_only:
        scheme_ids = [s for s in (scheme_ids if scheme_ids is not None else saved) if s in saved]
    items, total = scheme_service.list_schemes(
        db, page=page, page_size=page_size, sort=sort, scheme_ids=scheme_ids, q=q, category=category, state=state,
        department=department, government_level=government_level)
    cards = [scheme_card(s, assessment_service.localized_explanation(db, latest[s.id], s, resolved_lang) if s.id in latest else None,
                         (s.id in saved) if user else None) for s in items]
    return paginated(cards, page, page_size, total)


@router.get("/{scheme_id}")
def get_scheme(scheme_id: uuid.UUID, request: Request, lang: str | None = None,
               user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    resolved_lang = request_lang(request, lang, user)
    s = scheme_service.get_public(db, scheme_id)
    assessment, saved = None, None
    if user:
        latest = assessment_service.latest_by_scheme(db, user.id).get(s.id)
        assessment = assessment_service.assessment_out(latest, s, resolved_lang, db) if latest else None
        saved = s.id in scheme_service.saved_ids(db, user.id)
    data = scheme_out(s, assessment, saved)
    data["sources"] = scheme_service.approved_sources(db, s.id)
    rule = assessment_service.active_rule(db, s.id)
    data["rule_version"] = rule.version if rule else None
    data["has_active_rules"] = rule is not None
    return ok(data)


@router.get("/{scheme_id}/sources")
def get_sources(scheme_id: uuid.UUID, db: Session = Depends(get_db)):
    scheme_service.get_public(db, scheme_id)
    return ok({"items": scheme_service.approved_sources(db, scheme_id)})
