import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.i18n import request_lang
from app.core.permissions import get_current_user
from app.core.responses import ok
from app.db.session import get_db
from app.models import Assessment, Scheme, User
from app.schemas.profile import profile_out
from app.schemas.scheme import scheme_card
from app.services import assessment_service, profile_service, scheme_service

router = APIRouter(prefix="/me", tags=["assessments"])


@router.post("/assessments/refresh")
def refresh(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = assessment_service.assess_user(db, user.id)
    return ok(result)


@router.get("/assessments")
def list_assessments(request: Request, history: bool = False, scheme_id: uuid.UUID | None = None,
                     limit: int = Query(100, ge=1, le=500), lang: str | None = None,
                     user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resolved_lang = request_lang(request, lang, user)
    schemes = {s.id: s for s in db.scalars(select(Scheme))}
    if history:
        q = select(Assessment).where(Assessment.user_id == user.id)
        if scheme_id:
            q = q.where(Assessment.scheme_id == scheme_id)
        rows = db.scalars(q.order_by(Assessment.created_at.desc()).limit(limit)).all()
    else:
        rows = [a for a in assessment_service.latest_by_scheme(db, user.id).values()
                if not scheme_id or a.scheme_id == scheme_id]
    return ok({"items": [assessment_service.assessment_out(a, schemes.get(a.scheme_id), resolved_lang, db) for a in rows]})


@router.get("/assessments/{assessment_id}")
def get_assessment(assessment_id: uuid.UUID, request: Request, lang: str | None = None,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resolved_lang = request_lang(request, lang, user)
    a = assessment_service.get_owned(db, user.id, assessment_id)
    out = assessment_service.assessment_out(a, db.get(Scheme, a.scheme_id), resolved_lang, db)
    snap = profile_service.profile_at_version(db, user.id, a.profile_version)  # E7: original profile version
    out["profile_snapshot"] = profile_out(snap) if snap else None
    return ok(out)


@router.get("/dashboard")
def dashboard(request: Request, lang: str | None = None, user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    resolved_lang = request_lang(request, lang, user)
    profile = profile_service.current_profile(db, user.id)
    latest = assessment_service.latest_by_scheme(db, user.id)
    saved = scheme_service.saved_ids(db, user.id)
    active = {s.id: s for s in db.scalars(select(Scheme).where(Scheme.status == "ACTIVE"))}
    groups = {"POTENTIALLY_ELIGIBLE": [], "MORE_INFORMATION_REQUIRED": [], "NOT_ELIGIBLE": []}
    for sid, a in latest.items():
        if sid in active:
            exp = assessment_service.localized_explanation(db, a, active[sid], resolved_lang)
            groups[a.result].append(scheme_card(active[sid], exp, sid in saved))
    since = datetime.now(timezone.utc) - timedelta(days=30)
    recent = sorted((s for s in active.values() if s.content_changed_at and s.content_changed_at >= since),
                    key=lambda s: s.content_changed_at, reverse=True)[:6]
    last = max((a.created_at for a in latest.values()), default=None)
    return ok({
        "profile": profile_out(profile) if profile else None,
        "completion": profile_service.completion(profile),
        "consent_for_matching": bool(profile and profile.consent_for_matching),
        "counts": {k: len(v) for k, v in groups.items()} | {"saved": len(saved), "active_schemes": len(active)},
        "potentially_eligible": groups["POTENTIALLY_ELIGIBLE"],
        "more_information_required": groups["MORE_INFORMATION_REQUIRED"],
        "not_eligible": groups["NOT_ELIGIBLE"],
        "saved": [scheme_card(active[s], assessment_service.localized_explanation(db, latest[s], active[s], resolved_lang) if s in latest else None, True)
                  for s in saved if s in active],
        "recently_updated": [scheme_card(s, assessment_service.localized_explanation(db, latest[s.id], s, resolved_lang) if s.id in latest else None,
                                         s.id in saved) for s in recent],
        "last_assessed_at": last.isoformat() if last else None,
    })
