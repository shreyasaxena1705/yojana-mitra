"""SQLAlchemy models. Table layout follows spec §10 with additions noted inline."""
import uuid
from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (Boolean, Computed, Date, DateTime, ForeignKey, Index, Integer, String, Text,
                        UniqueConstraint, BigInteger)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.db.base import Base, CreatedMixin, IdMixin, utcnow

UUIDFK = UUID(as_uuid=True)


class User(IdMixin, CreatedMixin, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="CITIZEN", nullable=False, index=True)
    preferred_language: Mapped[str] = mapped_column(String(8), default="en", nullable=False, server_default="en")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    deletion_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class RefreshToken(IdMixin, CreatedMixin, Base):
    """Addition to §10: needed for revocable refresh tokens (logout, rotation)."""
    __tablename__ = "refresh_tokens"
    user_id: Mapped[uuid.UUID] = mapped_column(UUIDFK, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserProfile(IdMixin, CreatedMixin, Base):
    """Each save creates a new immutable row (profile_version) so old assessments stay explainable."""
    __tablename__ = "user_profiles"
    __table_args__ = (UniqueConstraint("user_id", "profile_version", name="uq_profile_user_version"),)
    user_id: Mapped[uuid.UUID] = mapped_column(UUIDFK, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    profile_version: Mapped[int] = mapped_column(Integer, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[str] = mapped_column(String(24), default="NOT_PROVIDED")
    state_code: Mapped[str | None] = mapped_column(String(8))
    district_code: Mapped[str | None] = mapped_column(String(16))
    location_type: Mapped[str] = mapped_column(String(16), default="UNKNOWN")
    occupation_code: Mapped[str | None] = mapped_column(String(40))
    education_level: Mapped[str | None] = mapped_column(String(40))
    annual_family_income_band: Mapped[str | None] = mapped_column(String(32))
    annual_family_income: Mapped[int | None] = mapped_column(BigInteger)  # optional exact value
    social_category: Mapped[str] = mapped_column(String(24), default="NOT_PROVIDED")
    disability_status: Mapped[str] = mapped_column(String(16), default="NOT_PROVIDED")
    landholding_band: Mapped[str | None] = mapped_column(String(32))
    farmer_type: Mapped[str | None] = mapped_column(String(32))
    consent_for_matching: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Scheme(IdMixin, CreatedMixin, Base):
    __tablename__ = "schemes"
    scheme_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[str] = mapped_column(String(255), nullable=False)
    government_level: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    state_scope: Mapped[list[str]] = mapped_column(ARRAY(String(8)), default=lambda: ["ALL"], nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    summary: Mapped[str] = mapped_column(Text, default="")
    benefits_json: Mapped[list] = mapped_column(JSONB, default=list)
    eligibility_summary: Mapped[str] = mapped_column(Text, default="")
    required_documents: Mapped[list] = mapped_column(JSONB, default=list)
    application_steps: Mapped[list] = mapped_column(JSONB, default=list)
    official_url: Mapped[str | None] = mapped_column(String(1024))
    status: Mapped[str] = mapped_column(String(16), default="DRAFT", nullable=False, index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    content_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    rules: Mapped[list["SchemeRule"]] = relationship(back_populates="scheme", order_by="SchemeRule.version")


class SchemeRule(IdMixin, CreatedMixin, Base):
    __tablename__ = "scheme_rules"
    __table_args__ = (UniqueConstraint("scheme_id", "version", name="uq_rule_scheme_version"),)
    scheme_id: Mapped[uuid.UUID] = mapped_column(UUIDFK, ForeignKey("schemes.id", ondelete="RESTRICT"), index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    rule_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    # DRAFT -> PENDING_REVIEW -> APPROVED -> (SCHEDULED) -> ACTIVE -> SUPERSEDED ; or REJECTED
    status: Mapped[str] = mapped_column(String(20), default="DRAFT", nullable=False, index=True)
    effective_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_document_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDFK, ForeignKey("document_versions.id", ondelete="SET NULL"))
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUIDFK, ForeignKey("users.id", ondelete="SET NULL"))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(UUIDFK, ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    scheme: Mapped[Scheme] = relationship(back_populates="rules")


class Assessment(IdMixin, CreatedMixin, Base):
    """Immutable snapshot; never updated in place."""
    __tablename__ = "assessments"
    __table_args__ = (Index("ix_assessments_user_scheme_created", "user_id", "scheme_id", "created_at"),)
    user_id: Mapped[uuid.UUID] = mapped_column(UUIDFK, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    scheme_id: Mapped[uuid.UUID] = mapped_column(UUIDFK, ForeignKey("schemes.id", ondelete="CASCADE"), index=True)
    profile_version: Mapped[int] = mapped_column(Integer, nullable=False)
    rule_id: Mapped[uuid.UUID] = mapped_column(UUIDFK, ForeignKey("scheme_rules.id", ondelete="RESTRICT"))
    rule_version: Mapped[int] = mapped_column(Integer, nullable=False)
    result: Mapped[str] = mapped_column(String(40), nullable=False)
    explanation_json: Mapped[dict] = mapped_column(JSONB, nullable=False)


class Document(IdMixin, CreatedMixin, Base):
    __tablename__ = "documents"
    scheme_id: Mapped[uuid.UUID | None] = mapped_column(UUIDFK, ForeignKey("schemes.id", ondelete="SET NULL"), index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    issuer: Mapped[str] = mapped_column(String(255), nullable=False)
    document_type: Mapped[str] = mapped_column(String(40), default="GUIDELINES")
    official_url: Mapped[str | None] = mapped_column(String(1024))
    current_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDFK, ForeignKey("document_versions.id", ondelete="SET NULL", use_alter=True, name="fk_documents_current_version"))
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUIDFK, ForeignKey("users.id", ondelete="SET NULL"))

    versions: Mapped[list["DocumentVersion"]] = relationship(
        back_populates="document", foreign_keys="DocumentVersion.document_id", order_by="DocumentVersion.created_at")


class DocumentVersion(IdMixin, CreatedMixin, Base):
    __tablename__ = "document_versions"
    __table_args__ = (UniqueConstraint("document_id", "checksum", name="uq_docver_document_checksum"),)
    document_id: Mapped[uuid.UUID] = mapped_column(UUIDFK, ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    version_label: Mapped[str] = mapped_column(String(64), nullable=False)
    publication_date: Mapped[date | None] = mapped_column(Date)
    effective_date: Mapped[date | None] = mapped_column(Date)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    source_url: Mapped[str | None] = mapped_column(String(1024))
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    page_count: Mapped[int | None] = mapped_column(Integer)
    # QUEUED / PROCESSING / NEEDS_REVIEW / FAILED  (ACTIVE / ARCHIVED derive from approval)
    extraction_status: Mapped[str] = mapped_column(String(20), default="QUEUED", nullable=False, index=True)
    approval_status: Mapped[str] = mapped_column(String(20), default="PENDING", nullable=False, index=True)
    extracted_pages: Mapped[list] = mapped_column(JSONB, default=list)  # [{page, text, ocr}]
    suggested_fields: Mapped[dict] = mapped_column(JSONB, default=dict)  # extraction-review suggestions
    warnings: Mapped[list] = mapped_column(JSONB, default=list)
    review_notes: Mapped[str | None] = mapped_column(Text)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(UUIDFK, ForeignKey("users.id", ondelete="SET NULL"))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(UUIDFK, ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    document: Mapped[Document] = relationship(back_populates="versions", foreign_keys=[document_id])


class DocumentChunk(IdMixin, CreatedMixin, Base):
    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("document_version_id", "chunk_index", name="uq_chunk_version_index"),
        Index("ix_chunks_tsv", "tsv", postgresql_using="gin"),
    )
    document_version_id: Mapped[uuid.UUID] = mapped_column(
        UUIDFK, ForeignKey("document_versions.id", ondelete="CASCADE"), index=True)
    scheme_id: Mapped[uuid.UUID | None] = mapped_column(UUIDFK, ForeignKey("schemes.id", ondelete="SET NULL"), index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer)
    page_end: Mapped[int | None] = mapped_column(Integer)
    section_title: Mapped[str | None] = mapped_column(String(500))
    token_count: Mapped[int] = mapped_column(Integer, default=0)
    is_ocr: Mapped[bool] = mapped_column(Boolean, default=False)
    embedding = mapped_column(Vector(settings.embedding_dim))
    embedding_model: Mapped[str | None] = mapped_column(String(120))
    tsv = mapped_column(TSVECTOR, Computed("to_tsvector('simple', coalesce(section_title,'') || ' ' || text)", persisted=True))


class PolicyChange(IdMixin, CreatedMixin, Base):
    __tablename__ = "policy_changes"
    scheme_id: Mapped[uuid.UUID | None] = mapped_column(UUIDFK, ForeignKey("schemes.id", ondelete="CASCADE"), index=True)
    old_version_id: Mapped[uuid.UUID | None] = mapped_column(UUIDFK, ForeignKey("document_versions.id", ondelete="SET NULL"))
    new_version_id: Mapped[uuid.UUID] = mapped_column(UUIDFK, ForeignKey("document_versions.id", ondelete="CASCADE"))
    change_type: Mapped[str] = mapped_column(String(24), nullable=False)  # ELIGIBILITY/BENEFIT/DOCUMENTS/DATES/PROCESS/CONTACT_LINK/OTHER
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    old_text: Mapped[str | None] = mapped_column(Text)
    new_text: Mapped[str | None] = mapped_column(Text)
    old_source_ref: Mapped[str | None] = mapped_column(String(255))
    new_source_ref: Mapped[str | None] = mapped_column(String(255))
    evidence_refs: Mapped[list] = mapped_column(JSONB, default=list)
    impact_level: Mapped[str] = mapped_column(String(10), default="UNKNOWN")
    proposed_rule_change: Mapped[dict | None] = mapped_column(JSONB)
    # CHANGE_CANDIDATE / PENDING_REVIEW / APPROVED / REJECTED / SCHEDULED / ACTIVE
    status: Mapped[str] = mapped_column(String(24), default="PENDING_REVIEW", nullable=False, index=True)
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(UUIDFK, ForeignKey("users.id", ondelete="SET NULL"))
    review_notes: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    effective_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_rule_id: Mapped[uuid.UUID | None] = mapped_column(UUIDFK, ForeignKey("scheme_rules.id", ondelete="SET NULL"))
    reassessment_status: Mapped[str | None] = mapped_column(String(24))  # REASSESSMENT_QUEUED / COMPLETE


class SavedScheme(IdMixin, CreatedMixin, Base):
    __tablename__ = "saved_schemes"
    __table_args__ = (UniqueConstraint("user_id", "scheme_id", name="uq_saved_user_scheme"),)
    user_id: Mapped[uuid.UUID] = mapped_column(UUIDFK, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    scheme_id: Mapped[uuid.UUID] = mapped_column(UUIDFK, ForeignKey("schemes.id", ondelete="CASCADE"))


class ChatSession(IdMixin, CreatedMixin, Base):
    __tablename__ = "chat_sessions"
    user_id: Mapped[uuid.UUID] = mapped_column(UUIDFK, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    scheme_id: Mapped[uuid.UUID | None] = mapped_column(UUIDFK, ForeignKey("schemes.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(200), default="New conversation")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ChatMessage(IdMixin, CreatedMixin, Base):
    __tablename__ = "chat_messages"
    session_id: Mapped[uuid.UUID] = mapped_column(UUIDFK, ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # user / assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    citations_json: Mapped[list] = mapped_column(JSONB, default=list)
    grounded: Mapped[bool | None] = mapped_column(Boolean)
    model_name: Mapped[str | None] = mapped_column(String(120))
    feedback: Mapped[str | None] = mapped_column(String(16))  # HELPFUL / NOT_HELPFUL


class IngestionJob(IdMixin, CreatedMixin, Base):
    __tablename__ = "ingestion_jobs"
    document_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDFK, ForeignKey("document_versions.id", ondelete="CASCADE"), index=True)
    job_type: Mapped[str] = mapped_column(String(20), default="INGEST")  # INGEST / REASSESS
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="QUEUED", nullable=False, index=True)
    current_step: Mapped[str | None] = mapped_column(String(40))
    error_message: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditLog(IdMixin, CreatedMixin, Base):
    __tablename__ = "audit_logs"
    actor_id: Mapped[uuid.UUID | None] = mapped_column(UUIDFK, ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target_type: Mapped[str] = mapped_column(String(40), nullable=False)
    target_id: Mapped[str | None] = mapped_column(String(64))
    metadata_json: Mapped[dict] = mapped_column(JSONB, default=dict)


Index("ix_audit_created", AuditLog.created_at)
