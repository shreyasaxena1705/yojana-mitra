from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import get_current_user
from app.core.ratelimit import check_rate
from app.core.responses import ok
from app.db.session import get_db
from app.models import User
from app.schemas.auth import LoginIn, RegisterIn, user_out
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])
COOKIE = "ym_refresh"


def _set_cookie(response: Response, raw: str) -> None:
    response.set_cookie(COOKIE, raw, httponly=True, secure=settings.cookie_secure, samesite="strict",
                        max_age=settings.refresh_token_days * 86400, path="/api/v1/auth")


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    check_rate(f"register:{_client(request)}", 10, 3600)
    user = auth_service.register(db, body.name, body.email, body.password, body.preferred_language)
    access, raw = auth_service.issue_tokens(db, user)
    _set_cookie(response, raw)
    return ok({"user": user_out(user), "access_token": access, "token_type": "bearer",
               "expires_in": settings.access_token_minutes * 60})


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    check_rate(f"login:{_client(request)}", 20, 300)
    check_rate(f"login-email:{body.email.lower()}", 8, 300)
    user = auth_service.authenticate(db, body.email, body.password)
    access, raw = auth_service.issue_tokens(db, user)
    _set_cookie(response, raw)
    return ok({"user": user_out(user), "access_token": access, "token_type": "bearer",
               "expires_in": settings.access_token_minutes * 60})


@router.post("/refresh")
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    user, access, raw = auth_service.rotate_refresh(db, request.cookies.get(COOKIE))
    _set_cookie(response, raw)
    return ok({"user": user_out(user), "access_token": access, "token_type": "bearer",
               "expires_in": settings.access_token_minutes * 60})


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db),
           _: User = Depends(get_current_user)):
    auth_service.logout(db, request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE, path="/api/v1/auth")
    response.status_code = 204
    return response


@router.post("/forgot-password", status_code=202)
def forgot_password(request: Request):
    """Email delivery is not configured in this build. The response is identical for every
    address so it never reveals whether an account exists (spec §3.1)."""
    check_rate(f"forgot:{_client(request)}", 5, 3600)
    return ok({"accepted": True, "email_configured": False,
               "message": "If password reset by email is enabled, a reset link will be sent. "
                          "Email delivery is not configured on this server yet; please contact the administrator."})
