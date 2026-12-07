from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import bad_request, conflict, not_found
from app.models import Document, DocumentVersion, SavedScheme, Scheme
from app.schemas.scheme import SchemeIn, SchemeUpdate
from app.services.audit_service import audit

SORTS = {"name": Scheme.name.asc(), "-name": Scheme.name.desc(), "updated": Scheme.updated_at.desc(),
         "verified": Scheme.last_verified_at.desc().nulls_last()}


def search_query(*, q: str | None, category: str | None, state: str | None, department: str | None,
                 government_level: str | None, statuses: tuple[str, ...] = ("ACTIVE",)):
    stmt = select(Scheme).where(Scheme.status.in_(statuses))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Scheme.name.ilike(like), Scheme.summary.ilike(like), Scheme.department.ilike(like),
                              Scheme.scheme_code.ilike(like)))
    if category:
        stmt = stmt.where(Scheme.category == category)
    if state:
        stmt = stmt.where(or_(Scheme.state_scope.any(state), Scheme.state_scope.any("ALL")))
    if department:
        stmt = stmt.where(Scheme.department.ilike(f"%{department}%"))
    if government_level:
        stmt = stmt.where(Scheme.government_level == government_level)
    return stmt


def list_schemes(db: Session, *, page: int, page_size: int, sort: str = "name", scheme_ids: list | None = None,
                 **filters) -> tuple[list[Scheme], int]:
    if sort not in SORTS:
        raise bad_request("Unknown sort option.")
    stmt = search_query(**filters)
    if scheme_ids is not None:
        stmt = stmt.where(Scheme.id.in_(scheme_ids))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(stmt.order_by(SORTS[sort], Scheme.id).offset((page - 1) * page_size).limit(page_size)).all()
    return list(items), total


def get_public(db: Session, scheme_id) -> Scheme:
    s = db.get(Scheme, scheme_id)
    if not s or s.status != "ACTIVE":
        raise not_found("Scheme")
    return s


def get_any(db: Session, scheme_id) -> Scheme:
    s = db.get(Scheme, scheme_id)
    if not s:
        raise not_found("Scheme")
    return s


def approved_sources(db: Session, scheme_id) -> list[dict]:
    rows = db.execute(
        select(Document, DocumentVersion).join(DocumentVersion, Document.current_version_id == DocumentVersion.id)
        .where(Document.scheme_id == scheme_id, DocumentVersion.approval_status == "APPROVED",
               Document.status == "ACTIVE")
        .order_by(DocumentVersion.publication_date.desc().nulls_last())
    ).all()
    return [{"document_id": str(d.id), "document_version_id": str(v.id), "title": d.title, "issuer": d.issuer,
             "document_type": d.document_type, "version_label": v.version_label,
             "publication_date": v.publication_date.isoformat() if v.publication_date else None,
             "effective_date": v.effective_date.isoformat() if v.effective_date else None,
             "retrieved_at": v.retrieved_at.isoformat() if v.retrieved_at else None,
             "url": v.source_url or d.official_url, "page_count": v.page_count} for d, v in rows]


def saved_ids(db: Session, user_id) -> set:
    return set(db.scalars(select(SavedScheme.scheme_id).where(SavedScheme.user_id == user_id)))


def create(db: Session, actor, data: SchemeIn) -> Scheme:
    if db.scalar(select(Scheme.id).where(Scheme.scheme_code == data.scheme_code)):
        raise conflict("A scheme with this code already exists.")
    s = Scheme(scheme_code=data.scheme_code, name=data.name, department=data.department,
               government_level=data.government_level, state_scope=data.state_scope, category=data.category,
               summary=data.summary, benefits_json=[b.model_dump() for b in data.benefits],
               eligibility_summary=data.eligibility_summary, required_documents=data.required_documents,
               application_steps=data.application_steps,
               official_url=str(data.official_url) if data.official_url else None,
               status="DRAFT", is_demo=data.is_demo)
    db.add(s)
    db.flush()
    audit(db, actor.id, "SCHEME_CREATED", "scheme", s.id, {"scheme_code": s.scheme_code})
    db.commit()
    return s


def update(db: Session, actor, scheme: Scheme, data: SchemeUpdate) -> Scheme:
    changes = data.model_dump(exclude_unset=True)
    mark_verified = changes.pop("mark_verified", False)
    if "benefits" in changes:
        scheme.benefits_json = [b.model_dump() for b in data.benefits or []]
        changes.pop("benefits")
    if "official_url" in changes:
        scheme.official_url = str(data.official_url) if data.official_url else None
        changes.pop("official_url")
    new_status = changes.get("status")
    if new_status == "ACTIVE" and scheme.status != "ACTIVE" and not (scheme.last_verified_at or mark_verified):
        raise conflict("A scheme must be verified against its official source before it can be activated.")
    content_fields = {"summary", "eligibility_summary", "required_documents", "application_steps"}
    for k, v in changes.items():
        setattr(scheme, k, v)
    now = datetime.now(timezone.utc)
    if mark_verified:
        scheme.last_verified_at = now
    if scheme.status == "ACTIVE" and content_fields & set(changes):
        scheme.content_changed_at = now
    action = {"ACTIVE": "SCHEME_PUBLISHED", "ARCHIVED": "SCHEME_ARCHIVED"}.get(new_status or "", "SCHEME_UPDATED")
    audit(db, actor.id, action, "scheme", scheme.id,
          {"fields": sorted(list(changes) + (["last_verified_at"] if mark_verified else []))})
    db.commit()
    return scheme


def toggle_saved(db: Session, user_id, scheme_id, save: bool) -> None:
    existing = db.scalar(select(SavedScheme).where(SavedScheme.user_id == user_id,
                                                   SavedScheme.scheme_id == scheme_id))
    if save and not existing:
        get_public(db, scheme_id)
        db.add(SavedScheme(user_id=user_id, scheme_id=scheme_id))
        db.commit()
    elif not save and existing:
        db.delete(existing)
        db.commit()
