import uuid
from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.core.permissions import require_admin, require_staff
from app.core.responses import ok, paginated
from app.db.session import get_db
from app.models import Document, DocumentVersion, IngestionJob, User
from app.services import document_service, job_service

router = APIRouter(prefix="/admin", tags=["admin-documents"])


class VersionReviewIn(BaseModel):
    decision: str = Field(pattern="^(APPROVE|REJECT)$")
    notes: str | None = Field(default=None, max_length=2000)


def _uuid_or_none(v: str | None):
    return uuid.UUID(v) if v else None


@router.post("/documents", status_code=202)
async def upload(file: UploadFile = File(...), title: str | None = Form(None), issuer: str | None = Form(None),
                 scheme_id: str | None = Form(None), document_id: str | None = Form(None),
                 version_label: str = Form("v1"), publication_date: date | None = Form(None),
                 effective_date: date | None = Form(None), source_url: str | None = Form(None),
                 document_type: str | None = Form(None),
                 actor: User = Depends(require_staff), db: Session = Depends(get_db)):
    if source_url and not source_url.startswith(("https://", "http://")):
        source_url = None
    ver, job = await document_service.upload(
        db, actor, file, title=title, issuer=issuer, scheme_id=_uuid_or_none(scheme_id),
        document_id=_uuid_or_none(document_id), version_label=version_label, publication_date=publication_date,
        effective_date=effective_date, source_url=source_url, document_type=document_type)
    return ok({"document_version": document_service.version_out(ver, job), "job_id": str(job.id)})


@router.get("/documents")
def list_documents(scheme_id: uuid.UUID | None = None, status: str | None = None, q: str | None = None,
                   page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                   _: User = Depends(require_staff), db: Session = Depends(get_db)):
    stmt = select(Document)
    if scheme_id:
        stmt = stmt.where(Document.scheme_id == scheme_id)
    if status:
        stmt = stmt.where(Document.status == status)
    if q:
        stmt = stmt.where(Document.title.ilike(f"%{q}%") | Document.issuer.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    docs = db.scalars(stmt.order_by(Document.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
    return paginated([document_service.document_out(db, d) for d in docs], page, page_size, total)


@router.get("/documents/{document_id}")
def get_document(document_id: uuid.UUID, _: User = Depends(require_staff), db: Session = Depends(get_db)):
    d = db.get(Document, document_id)
    if not d:
        raise not_found("Document")
    return ok(document_service.document_out(db, d))


@router.delete("/documents/{document_id}", status_code=204)
def archive_document(document_id: uuid.UUID, actor: User = Depends(require_admin), db: Session = Depends(get_db)):
    d = db.get(Document, document_id)
    if not d:
        raise not_found("Document")
    document_service.archive_document(db, actor, d)


@router.get("/document-versions/{version_id}")
def get_version(version_id: uuid.UUID, _: User = Depends(require_staff), db: Session = Depends(get_db)):
    v = db.get(DocumentVersion, version_id)
    if not v:
        raise not_found("Document version")
    out = document_service.version_out(v, document_service.latest_job(db, v.id), include_text=True)
    d = db.get(Document, v.document_id)
    out["document"] = {"id": str(d.id), "title": d.title, "issuer": d.issuer,
                       "scheme_id": str(d.scheme_id) if d.scheme_id else None}
    return ok(out)


@router.post("/document-versions/{version_id}/review")
def review_version(version_id: uuid.UUID, body: VersionReviewIn, actor: User = Depends(require_admin),
                   db: Session = Depends(get_db)):
    v = db.get(DocumentVersion, version_id)
    if not v:
        raise not_found("Document version")
    return ok(document_service.version_out(document_service.review_version(db, actor, v, body.decision, body.notes)))


@router.post("/documents/{version_id}/reprocess", status_code=202)
def reprocess(version_id: uuid.UUID, actor: User = Depends(require_staff), db: Session = Depends(get_db)):
    """Spec path is /admin/documents/{id}/reprocess; {id} is the document *version* to retry."""
    v = db.get(DocumentVersion, version_id)
    if not v:
        raise not_found("Document version")
    job = document_service.reprocess(db, actor, v)
    return ok({"job": job_service.job_out(job)})


@router.get("/jobs")
def list_jobs(status: str | None = None, _: User = Depends(require_staff), db: Session = Depends(get_db)):
    q = select(IngestionJob)
    if status:
        q = q.where(IngestionJob.status == status)
    return ok({"items": [job_service.job_out(j) for j in db.scalars(q.order_by(IngestionJob.created_at.desc())
                                                                       .limit(100))]})


@router.get("/jobs/{job_id}")
def get_job(job_id: uuid.UUID, _: User = Depends(require_staff), db: Session = Depends(get_db)):
    j = db.get(IngestionJob, job_id)
    if not j:
        raise not_found("Job")
    return ok(job_service.job_out(j))
