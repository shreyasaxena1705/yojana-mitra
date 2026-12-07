"""Yojana Mitra API entry point."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1 import (admin_documents, admin_policy, admin_schemes, assessments, auth, chat, meta, profile,
                        saved_schemes, schemes)
from app.core.config import settings
from app.core.errors import install_error_handlers
from app.core.logging import configure_logging
from app.core.responses import ok
from app.db.session import SessionLocal

configure_logging()
log = logging.getLogger("yojana")


@asynccontextmanager
async def lifespan(_: FastAPI):
    from app.services.auth_service import ensure_first_admin
    from app.services.job_service import start_inline_worker
    with SessionLocal() as db:
        ensure_first_admin(db)
    stop = start_inline_worker()
    yield
    if stop:
        stop.set()


app = FastAPI(title="Yojana Mitra API", version="1.0.0", lifespan=lifespan,
              docs_url=None if settings.is_production else "/docs", redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                   allow_headers=["Authorization", "Content-Type", "X-Request-ID"])
install_error_handlers(app)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


for r in (auth, profile, assessments, schemes, saved_schemes, chat, meta, admin_schemes, admin_documents,
          admin_policy):
    app.include_router(r.router, prefix="/api/v1")


@app.get("/api/v1/health")
def health():
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return ok({"status": "ok"})
