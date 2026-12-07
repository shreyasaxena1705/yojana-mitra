from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError, conflict
from app.core.security import (create_access_token, hash_password, hash_token, new_refresh_token,
                               verify_password)
from app.models import RefreshToken, User
from app.services.audit_service import audit

INVALID_LOGIN = AppError(401, "INVALID_CREDENTIALS", "Email or password is incorrect.")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def register(db: Session, name: str, email: str, password: str, preferred_language: str = "en") -> User:
    email = email.lower().strip()
    if db.scalar(select(User.id).where(func.lower(User.email) == email)):
        # Registration has to say something here; the message stays generic and login
        # never reveals whether an account exists.
        raise conflict("An account with this email cannot be created. Try signing in instead.")
    lang = "hi" if preferred_language == "hi" else "en"
    user = User(email=email, display_name=name, password_hash=hash_password(password),
                role="CITIZEN", preferred_language=lang)
    db.add(user)
    db.flush()
    audit(db, user.id, "USER_REGISTERED", "user", user.id, {"preferred_language": lang})
    db.commit()
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower().strip()))
    if not user:
        hash_password(password)  # equalise timing so response time does not reveal existence
        raise INVALID_LOGIN
    if not verify_password(password, user.password_hash) or not user.is_active:
        raise INVALID_LOGIN
    return user


def issue_tokens(db: Session, user: User) -> tuple[str, str]:
    raw, hashed = new_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=hashed,
                        expires_at=_now() + timedelta(days=settings.refresh_token_days)))
    db.commit()
    return create_access_token(str(user.id), user.role), raw


def rotate_refresh(db: Session, raw: str | None) -> tuple[User, str, str]:
    if not raw:
        raise AppError(401, "UNAUTHORIZED", "Your session has ended. Please sign in again.")
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)).with_for_update())
    if not token or token.revoked_at or token.expires_at < _now():
        if token and token.revoked_at:  # reuse of a rotated token: revoke the whole family
            revoke_all(db, token.user_id)
        raise AppError(401, "UNAUTHORIZED", "Your session has ended. Please sign in again.")
    user = db.get(User, token.user_id)
    if not user or not user.is_active:
        raise AppError(401, "UNAUTHORIZED", "Your session has ended. Please sign in again.")
    token.revoked_at = _now()
    access, new_raw = issue_tokens(db, user)
    return user, access, new_raw


def logout(db: Session, raw: str | None) -> None:
    if raw:
        db.execute(update(RefreshToken).where(RefreshToken.token_hash == hash_token(raw),
                                              RefreshToken.revoked_at.is_(None)).values(revoked_at=_now()))
        db.commit()


def revoke_all(db: Session, user_id) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user_id,
                                          RefreshToken.revoked_at.is_(None)).values(revoked_at=_now()))
    db.commit()


def change_password(db: Session, user: User, current: str, new: str) -> None:
    if not verify_password(current, user.password_hash):
        raise AppError(400, "INVALID_PASSWORD", "Your current password is incorrect.",
                       [{"field": "current_password", "issue": "Incorrect password."}])
    user.password_hash = hash_password(new)
    audit(db, user.id, "PASSWORD_CHANGED", "user", user.id)
    db.commit()
    revoke_all(db, user.id)


def request_deletion(db: Session, user: User) -> None:
    """Deactivates the account now; data is purged by the retention job (docs/privacy.md)."""
    user.deletion_requested_at = _now()
    user.is_active = False
    audit(db, user.id, "ACCOUNT_DELETION_REQUESTED", "user", user.id)
    db.commit()
    revoke_all(db, user.id)


def ensure_first_admin(db: Session) -> None:
    """Create the bootstrap admin from env vars if no admin exists yet."""
    if not (settings.first_admin_email and settings.first_admin_password):
        return
    if db.scalar(select(User.id).where(User.role == "ADMIN").limit(1)):
        return
    email = settings.first_admin_email.lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user:
        user.role = "ADMIN"
    else:
        user = User(email=email, display_name="Administrator", role="ADMIN",
                    password_hash=hash_password(settings.first_admin_password))
        db.add(user)
    db.flush()
    audit(db, None, "BOOTSTRAP_ADMIN", "user", user.id)
    db.commit()
