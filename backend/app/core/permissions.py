"""Authentication and role dependencies. Every private route goes through these."""
from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.errors import AppError, forbidden
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User

CITIZEN, CONTENT_MANAGER, ADMIN = "CITIZEN", "CONTENT_MANAGER", "ADMIN"
ROLES = (CITIZEN, CONTENT_MANAGER, ADMIN)


def _unauthorized() -> AppError:
    return AppError(401, "UNAUTHORIZED", "Please sign in to continue.")


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise _unauthorized()
    payload = decode_access_token(auth[7:].strip())
    if not payload:
        raise _unauthorized()
    user = db.get(User, payload["sub"]) if payload.get("sub") else None
    if not user or not user.is_active:
        raise _unauthorized()
    return user


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    if not request.headers.get("authorization"):
        return None
    try:
        return get_current_user(request, db)
    except AppError:
        return None


def require_roles(*roles: str):
    def dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise forbidden()
        return user
    return dep


require_admin = require_roles(ADMIN)
require_staff = require_roles(ADMIN, CONTENT_MANAGER)
