from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import UserProfile
from app.schemas.profile import ProfileIn


def current_profile(db: Session, user_id) -> UserProfile | None:
    return db.scalar(select(UserProfile).where(UserProfile.user_id == user_id)
                     .order_by(UserProfile.profile_version.desc()).limit(1))


def profile_at_version(db: Session, user_id, version: int) -> UserProfile | None:
    return db.scalar(select(UserProfile).where(UserProfile.user_id == user_id,
                                               UserProfile.profile_version == version))


def save_profile(db: Session, user_id, data: ProfileIn) -> tuple[UserProfile, bool]:
    """Create a new immutable profile version. Returns (profile, changed)."""
    current = current_profile(db, user_id)
    values = data.model_dump()
    if current and all(getattr(current, k) == v for k, v in values.items()):
        return current, False
    next_version = (db.scalar(select(func.max(UserProfile.profile_version))
                              .where(UserProfile.user_id == user_id)) or 0) + 1
    consent_at = None
    if data.consent_for_matching:
        consent_at = current.consent_at if (current and current.consent_for_matching) else datetime.now(timezone.utc)
    profile = UserProfile(user_id=user_id, profile_version=next_version, consent_at=consent_at, **values)
    db.add(profile)
    db.commit()
    return profile, True


def profile_as_facts_input(p: UserProfile) -> dict:
    return {f: getattr(p, f) for f in ProfileIn.model_fields}


def completion(p: UserProfile | None) -> dict:
    """Profile-completion indicator for the dashboard."""
    tracked = ["full_name", "date_of_birth", "gender", "state_code", "district_code", "location_type",
               "occupation_code", "education_level", "annual_family_income_band", "social_category"]
    if not p:
        return {"percent": 0, "missing": tracked}
    missing = [f for f in tracked if getattr(p, f) in (None, "", "NOT_PROVIDED", "UNKNOWN")]
    return {"percent": round(100 * (len(tracked) - len(missing)) / len(tracked)), "missing": missing}
