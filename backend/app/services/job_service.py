"""DB-backed background jobs (ADR 0003).

Jobs are rows in ingestion_jobs and are claimed with SELECT ... FOR UPDATE SKIP LOCKED.
JOBS_MODE=inline starts one polling worker thread inside the API process (development and
small pilot). JOBS_MODE=worker leaves jobs for `python -m app.workers.runner`, which can
run as several separate processes.
"""
import logging
import threading
import time
import traceback
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import IngestionJob

log = logging.getLogger("yojana.jobs")
MAX_ATTEMPTS = 3


def _now():
    return datetime.now(timezone.utc)


def enqueue(db: Session, job_type: str, payload: dict, document_version_id=None, commit: bool = True) -> IngestionJob:
    job = IngestionJob(job_type=job_type, payload=payload, document_version_id=document_version_id, status="QUEUED")
    db.add(job)
    db.flush()
    if commit:
        db.commit()
    return job


def work_forever(poll_seconds: float = 2.0, stop: threading.Event | None = None) -> None:
    from app.db.session import SessionLocal
    from app.services.assessment_service import promote_due_rules
    last_promote = 0.0
    while not (stop and stop.is_set()):
        try:
            with SessionLocal() as db:
                if time.monotonic() - last_promote > 60:  # activate SCHEDULED rules that are now due
                    for scheme_id in promote_due_rules(db):
                        enqueue(db, "REASSESS", {"scheme_id": str(scheme_id)})
                    last_promote = time.monotonic()
                job = claim_next(db)
                if job:
                    run_job(db, job)
                    continue
        except Exception:
            log.exception("Job worker loop error")
        time.sleep(poll_seconds)


def start_inline_worker() -> threading.Event | None:
    if settings.jobs_mode != "inline":
        return None
    stop = threading.Event()
    threading.Thread(target=work_forever, kwargs={"stop": stop}, daemon=True, name="inline-jobs").start()
    return stop


def claim_next(db: Session) -> IngestionJob | None:
    job = db.scalar(select(IngestionJob).where(IngestionJob.status == "QUEUED")
                    .order_by(IngestionJob.created_at).limit(1).with_for_update(skip_locked=True))
    if job:
        job.status, job.started_at = "PROCESSING", _now()
        db.commit()
    return job


def run_job(db: Session, job: IngestionJob) -> None:
    from app.services import document_service, policy_service  # avoid import cycles

    job.status, job.started_at, job.attempts = "PROCESSING", _now(), (job.attempts or 0) + 1
    job.error_message = None
    db.commit()

    def step(name: str) -> None:
        job.current_step = name
        db.commit()

    try:
        if job.job_type == "INGEST":
            document_service.run_ingestion(db, job.document_version_id, step)
        elif job.job_type == "REASSESS":
            policy_service.run_reassessment(db, job.payload["scheme_id"], step)
        else:
            raise ValueError(f"Unknown job type {job.job_type}")
        job.status, job.finished_at = "COMPLETE", _now()
        db.commit()
    except Exception as exc:  # recorded for the admin; never silently ignored
        db.rollback()
        log.error("Job %s failed at %s: %s", job.id, job.current_step, traceback.format_exc())
        job = db.get(IngestionJob, job.id)
        job.status, job.finished_at = "FAILED", _now()
        job.error_message = f"{type(exc).__name__}: {exc}"[:2000]
        db.commit()
        if job.job_type == "INGEST":
            document_service.mark_failed(db, job.document_version_id, job.current_step, job.error_message)


def job_out(j: IngestionJob) -> dict:
    return {"id": str(j.id), "job_type": j.job_type, "status": j.status, "current_step": j.current_step,
            "error_message": j.error_message, "attempts": j.attempts,
            "document_version_id": str(j.document_version_id) if j.document_version_id else None,
            "created_at": j.created_at.isoformat(), "started_at": j.started_at.isoformat() if j.started_at else None,
            "finished_at": j.finished_at.isoformat() if j.finished_at else None}
