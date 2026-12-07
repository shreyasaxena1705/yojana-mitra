"""/me, /me/profile and account settings."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.core.responses import ok
from app.db.session import get_db
from app.models import User
from app.schemas.auth import ChangePasswordIn, UpdateAccountIn, user_out
from app.schemas.profile import ProfileIn, profile_out
from app.services import assessment_service, auth_service, profile_service
from app.services.audit_service import audit

router = APIRouter(prefix="/me", tags=["me"])


@router.get("")
def me(user: User = Depends(get_current_user)):
    return ok(user_out(user))


@router.patch("")
def update_account(body: UpdateAccountIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.display_name is not None:
        user.display_name = " ".join(body.display_name.split())
    if body.preferred_language is not None:
        user.preferred_language = body.preferred_language
    db.commit()
    return ok(user_out(user))


@router.post("/password", status_code=204)
def change_password(body: ChangePasswordIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    auth_service.change_password(db, user, body.current_password, body.new_password)


@router.post("/deletion-request", status_code=202)
def request_deletion(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    auth_service.request_deletion(db, user)
    return ok({"deletion_requested": True})


@router.get("/profile")
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = profile_service.current_profile(db, user.id)
    return ok({"profile": profile_out(p) if p else None, "completion": profile_service.completion(p)})


@router.put("/profile")
def put_profile(body: ProfileIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile, changed = profile_service.save_profile(db, user.id, body)
    assessed = None
    if changed:
        audit(db, user.id, "PROFILE_SAVED", "user_profile", profile.id, {"version": profile.profile_version})
        db.commit()
        # Spec §5.9: re-assess after a profile change. Synchronous: the pilot has tens of schemes.
        assessed = assessment_service.assess_user(db, user.id, profile=profile)
    return ok({"profile_id": str(profile.id), "profile_version": profile.profile_version, "saved": True,
               "changed": changed, "assessment": assessed, "profile": profile_out(profile)})


@router.delete("/profile", status_code=204)
def withdraw_consent(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Withdraw matching consent by saving a version without consent. History is kept for audit."""
    p = profile_service.current_profile(db, user.id)
    if p and p.consent_for_matching:
        data = ProfileIn(**{**profile_service.profile_as_facts_input(p), "consent_for_matching": False})
        profile_service.save_profile(db, user.id, data)
        audit(db, user.id, "CONSENT_WITHDRAWN", "user", user.id)
        db.commit()
