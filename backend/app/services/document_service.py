"""Document library, versioning and the ingestion pipeline (spec §7)."""
import hashlib
import os
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError, conflict, not_found, validation
from app.models import Document, DocumentChunk, DocumentVersion, IngestionJob, Scheme
from app.services import job_service
from app.services.audit_service import audit

ALLOWED_EXT = {".pdf"}
ALLOWED_MIME = {"application/pdf", "application/x-pdf", "application/octet-stream"}


def _now():
    return datetime.now(timezone.utc)


def _storage_root() -> Path:
    root = Path(settings.upload_storage_path).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


async def _save_upload(file: UploadFile, dest: Path) -> tuple[int, str]:
    """Stream to disk with a size cap and magic-byte check; return (size, sha256)."""
    limit = settings.max_upload_mb * 1024 * 1024
    sha, size, first = hashlib.sha256(), 0, True
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    try:
        with open(tmp, "wb") as out:
            while chunk := await file.read(1024 * 1024):
                if first:
                    if not chunk.startswith(b"%PDF-"):
                        raise validation("The file is not a valid PDF.", [{"field": "file", "issue": "Not a PDF."}])
                    first = False
                size += len(chunk)
                if size > limit:
                    raise AppError(413, "PAYLOAD_TOO_LARGE", f"File is larger than {settings.max_upload_mb} MB.")
                sha.update(chunk)
                out.write(chunk)
        if size == 0:
            raise validation("The file is empty.", [{"field": "file", "issue": "Empty file."}])
        os.replace(tmp, dest)
        os.chmod(dest, 0o440)  # original is kept unchanged
    finally:
        if tmp.exists():
            tmp.unlink()
    return size, sha.hexdigest()


async def upload(db: Session, actor, file: UploadFile, *, title: str | None, issuer: str | None, scheme_id,
                 document_id, version_label: str, publication_date: date | None, effective_date: date | None,
                 source_url: str | None, document_type: str | None) -> tuple[DocumentVersion, IngestionJob]:
    name = os.path.basename(file.filename or "document.pdf")
    if Path(name).suffix.lower() not in ALLOWED_EXT:
        raise validation("Only PDF files are accepted.", [{"field": "file", "issue": "Unsupported file type."}])
    if file.content_type and file.content_type not in ALLOWED_MIME:
        raise validation("Only PDF files are accepted.", [{"field": "file", "issue": "Unsupported content type."}])

    if document_id:
        doc = db.get(Document, document_id)
        if not doc:
            raise not_found("Document")
    else:
        if not title or not issuer:
            raise validation("Title and issuing authority are required for a new document.",
                             [{"field": "title", "issue": "Required."}, {"field": "issuer", "issue": "Required."}])
        if scheme_id and not db.get(Scheme, scheme_id):
            raise not_found("Scheme")
        doc = Document(title=title.strip(), issuer=issuer.strip(), scheme_id=scheme_id, official_url=source_url,
                       document_type=document_type or "GUIDELINES", created_by=actor.id)
        db.add(doc)
        db.flush()

    version_id = uuid.uuid4()
    dest = _storage_root() / str(doc.id) / f"{version_id}.pdf"
    size, checksum = await _save_upload(file, dest)

    dup = db.scalar(select(DocumentVersion).where(DocumentVersion.checksum == checksum))
    if dup:
        dest.unlink(missing_ok=True)
        db.rollback()
        raise conflict(f"This exact file was already uploaded (version '{dup.version_label}'). "
                       "Use Reprocess on that version instead.")

    ver = DocumentVersion(id=version_id, document_id=doc.id, version_label=version_label.strip() or "v1",
                          publication_date=publication_date, effective_date=effective_date, source_url=source_url,
                          file_path=str(dest), original_filename=name[:255], size_bytes=size, checksum=checksum,
                          extraction_status="QUEUED", approval_status="PENDING", uploaded_by=actor.id)
    db.add(ver)
    db.flush()
    job = job_service.enqueue(db, "INGEST", {}, document_version_id=ver.id, commit=False)
    audit(db, actor.id, "DOCUMENT_UPLOADED", "document_version", ver.id,
          {"document_id": str(doc.id), "checksum": checksum, "filename": name})
    db.commit()
    return ver, job


def run_ingestion(db: Session, version_id, step) -> None:
    from app.workflows.document_ingestion_graph import run_document_ingestion
    run_document_ingestion(db, version_id, step)


def mark_failed(db: Session, version_id, step: str | None, error: str) -> None:
    ver = db.get(DocumentVersion, version_id)
    if ver:
        ver.extraction_status = "FAILED"
        ver.warnings = list(ver.warnings or []) + [f"Failed at step '{step}': {error}"]
        db.commit()


def reprocess(db: Session, actor, version: DocumentVersion) -> IngestionJob:
    if version.extraction_status in ("QUEUED", "PROCESSING"):
        raise conflict("This version is already being processed.")
    if version.approval_status == "APPROVED":
        raise conflict("An approved version cannot be reprocessed. Upload a new version instead.")
    db.execute(delete(DocumentChunk).where(DocumentChunk.document_version_id == version.id))
    version.extraction_status, version.warnings = "QUEUED", []
    job = job_service.enqueue(db, "INGEST", {"retry": True}, document_version_id=version.id, commit=False)
    audit(db, actor.id, "DOCUMENT_REPROCESS", "document_version", version.id)
    db.commit()
    return job


def review_version(db: Session, actor, version: DocumentVersion, decision: str, notes: str | None) -> DocumentVersion:
    if version.extraction_status != "NEEDS_REVIEW" or version.approval_status != "PENDING":
        raise conflict("This version is not waiting for review.")
    doc = db.get(Document, version.document_id)
    now = _now()
    if decision == "APPROVE":
        if doc.current_version_id and doc.current_version_id != version.id:
            prev = db.get(DocumentVersion, doc.current_version_id)
            prev.approval_status = "ARCHIVED"  # kept, just no longer current
        version.approval_status, version.approved_by, version.approved_at = "APPROVED", actor.id, now
        doc.current_version_id = version.id
        if doc.scheme_id:
            db.get(Scheme, doc.scheme_id).content_changed_at = now
    else:
        if not notes:
            raise validation("Please give a reason for rejecting.", [{"field": "notes", "issue": "Required."}])
        version.approval_status = "REJECTED"
    version.review_notes = notes
    audit(db, actor.id, f"DOCUMENT_VERSION_{version.approval_status}", "document_version", version.id,
          {"document_id": str(doc.id), "notes": notes})
    db.commit()
    return version


def archive_document(db: Session, actor, doc: Document) -> None:
    doc.status = "ARCHIVED"
    audit(db, actor.id, "DOCUMENT_ARCHIVED", "document", doc.id)
    db.commit()


def version_status(v: DocumentVersion) -> str:
    """Single display status for the admin (spec §7.5 statuses)."""
    if v.approval_status == "APPROVED":
        return "ACTIVE"
    if v.approval_status in ("ARCHIVED", "REJECTED"):
        return v.approval_status
    return v.extraction_status


def version_out(v: DocumentVersion, job: IngestionJob | None = None, include_text: bool = False) -> dict:
    out = {"id": str(v.id), "document_id": str(v.document_id), "version_label": v.version_label,
           "publication_date": v.publication_date.isoformat() if v.publication_date else None,
           "effective_date": v.effective_date.isoformat() if v.effective_date else None,
           "retrieved_at": v.retrieved_at.isoformat() if v.retrieved_at else None, "source_url": v.source_url,
           "original_filename": v.original_filename, "size_bytes": v.size_bytes, "checksum": v.checksum,
           "page_count": v.page_count, "extraction_status": v.extraction_status,
           "approval_status": v.approval_status, "status": version_status(v), "warnings": v.warnings or [],
           "review_notes": v.review_notes, "created_at": v.created_at.isoformat(),
           "approved_at": v.approved_at.isoformat() if v.approved_at else None,
           "job": job_service.job_out(job) if job else None}
    if include_text:
        out["pages"] = v.extracted_pages or []
        out["suggested_fields"] = v.suggested_fields or {}
    return out


def latest_job(db: Session, version_id) -> IngestionJob | None:
    return db.scalar(select(IngestionJob).where(IngestionJob.document_version_id == version_id)
                     .order_by(IngestionJob.created_at.desc()).limit(1))


def document_out(db: Session, d: Document) -> dict:
    scheme = db.get(Scheme, d.scheme_id) if d.scheme_id else None
    return {"id": str(d.id), "title": d.title, "issuer": d.issuer, "document_type": d.document_type,
            "official_url": d.official_url, "status": d.status, "scheme_id": str(d.scheme_id) if d.scheme_id else None,
            "scheme_name": scheme.name if scheme else None,
            "current_version_id": str(d.current_version_id) if d.current_version_id else None,
            "created_at": d.created_at.isoformat(),
            "versions": [version_out(v, latest_job(db, v.id)) for v in reversed(d.versions)]}
