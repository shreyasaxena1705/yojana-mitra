"""Initial schema (spec §10) with pgvector.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-07
"""
import os

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql as pg

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "1536"))
UUID = pg.UUID(as_uuid=True)
TS = sa.DateTime(timezone=True)


def _id():
    return sa.Column("id", UUID, primary_key=True)


def _created():
    return sa.Column("created_at", TS, nullable=False, server_default=sa.text("now()"))


def _fk(col, target, ondelete, nullable=True, index=False):
    return sa.Column(col, UUID, sa.ForeignKey(target, ondelete=ondelete), nullable=nullable, index=index)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "users", _id(), _created(),
        sa.Column("email", sa.String(254), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("role", sa.String(32), nullable=False, server_default="CITIZEN", index=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("deletion_requested_at", TS),
        sa.Column("updated_at", TS, server_default=sa.text("now()")),
    )
    op.create_table(
        "refresh_tokens", _id(), _created(),
        _fk("user_id", "users.id", "CASCADE", nullable=False, index=True),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", TS, nullable=False),
        sa.Column("revoked_at", TS),
    )
    op.create_table(
        "user_profiles", _id(), _created(),
        _fk("user_id", "users.id", "CASCADE", nullable=False, index=True),
        sa.Column("profile_version", sa.Integer, nullable=False),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("date_of_birth", sa.Date),
        sa.Column("gender", sa.String(24), server_default="NOT_PROVIDED"),
        sa.Column("state_code", sa.String(8)),
        sa.Column("district_code", sa.String(16)),
        sa.Column("location_type", sa.String(16), server_default="UNKNOWN"),
        sa.Column("occupation_code", sa.String(40)),
        sa.Column("education_level", sa.String(40)),
        sa.Column("annual_family_income_band", sa.String(32)),
        sa.Column("annual_family_income", sa.BigInteger),
        sa.Column("social_category", sa.String(24), server_default="NOT_PROVIDED"),
        sa.Column("disability_status", sa.String(16), server_default="NOT_PROVIDED"),
        sa.Column("landholding_band", sa.String(32)),
        sa.Column("farmer_type", sa.String(32)),
        sa.Column("consent_for_matching", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("consent_at", TS),
        sa.UniqueConstraint("user_id", "profile_version", name="uq_profile_user_version"),
    )
    op.create_table(
        "schemes", _id(), _created(),
        sa.Column("scheme_code", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("department", sa.String(255), nullable=False),
        sa.Column("government_level", sa.String(16), nullable=False, index=True),
        sa.Column("state_scope", pg.ARRAY(sa.String(8)), nullable=False, server_default="{ALL}"),
        sa.Column("category", sa.String(40), nullable=False, index=True),
        sa.Column("summary", sa.Text, server_default=""),
        sa.Column("benefits_json", pg.JSONB, server_default="[]"),
        sa.Column("eligibility_summary", sa.Text, server_default=""),
        sa.Column("required_documents", pg.JSONB, server_default="[]"),
        sa.Column("application_steps", pg.JSONB, server_default="[]"),
        sa.Column("official_url", sa.String(1024)),
        sa.Column("status", sa.String(16), nullable=False, server_default="DRAFT", index=True),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("last_verified_at", TS),
        sa.Column("content_changed_at", TS),
        sa.Column("updated_at", TS, server_default=sa.text("now()")),
    )
    op.create_index("ix_schemes_state_scope", "schemes", ["state_scope"], postgresql_using="gin")

    op.create_table(
        "documents", _id(), _created(),
        _fk("scheme_id", "schemes.id", "SET NULL", index=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("issuer", sa.String(255), nullable=False),
        sa.Column("document_type", sa.String(40), server_default="GUIDELINES"),
        sa.Column("official_url", sa.String(1024)),
        sa.Column("current_version_id", UUID),
        sa.Column("status", sa.String(20), nullable=False, server_default="ACTIVE"),
        _fk("created_by", "users.id", "SET NULL"),
    )
    op.create_table(
        "document_versions", _id(), _created(),
        _fk("document_id", "documents.id", "CASCADE", nullable=False, index=True),
        sa.Column("version_label", sa.String(64), nullable=False),
        sa.Column("publication_date", sa.Date),
        sa.Column("effective_date", sa.Date),
        sa.Column("retrieved_at", TS, server_default=sa.text("now()")),
        sa.Column("source_url", sa.String(1024)),
        sa.Column("file_path", sa.String(1024), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("size_bytes", sa.BigInteger, nullable=False),
        sa.Column("checksum", sa.String(64), nullable=False, index=True),
        sa.Column("page_count", sa.Integer),
        sa.Column("extraction_status", sa.String(20), nullable=False, server_default="QUEUED", index=True),
        sa.Column("approval_status", sa.String(20), nullable=False, server_default="PENDING", index=True),
        sa.Column("extracted_pages", pg.JSONB, server_default="[]"),
        sa.Column("suggested_fields", pg.JSONB, server_default="{}"),
        sa.Column("warnings", pg.JSONB, server_default="[]"),
        sa.Column("review_notes", sa.Text),
        _fk("uploaded_by", "users.id", "SET NULL"),
        _fk("approved_by", "users.id", "SET NULL"),
        sa.Column("approved_at", TS),
        sa.UniqueConstraint("document_id", "checksum", name="uq_docver_document_checksum"),
    )
    op.create_foreign_key("fk_documents_current_version", "documents", "document_versions",
                          ["current_version_id"], ["id"], ondelete="SET NULL")

    op.create_table(
        "scheme_rules", _id(), _created(),
        _fk("scheme_id", "schemes.id", "RESTRICT", nullable=False, index=True),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("rule_json", pg.JSONB, nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="DRAFT", index=True),
        sa.Column("effective_from", TS),
        sa.Column("effective_to", TS),
        _fk("source_document_version_id", "document_versions.id", "SET NULL"),
        sa.Column("notes", sa.Text),
        _fk("created_by", "users.id", "SET NULL"),
        _fk("approved_by", "users.id", "SET NULL"),
        sa.Column("approved_at", TS),
        sa.UniqueConstraint("scheme_id", "version", name="uq_rule_scheme_version"),
    )
    op.create_table(
        "assessments", _id(), _created(),
        _fk("user_id", "users.id", "CASCADE", nullable=False, index=True),
        _fk("scheme_id", "schemes.id", "CASCADE", nullable=False, index=True),
        sa.Column("profile_version", sa.Integer, nullable=False),
        _fk("rule_id", "scheme_rules.id", "RESTRICT", nullable=False),
        sa.Column("rule_version", sa.Integer, nullable=False),
        sa.Column("result", sa.String(40), nullable=False),
        sa.Column("explanation_json", pg.JSONB, nullable=False),
    )
    op.create_index("ix_assessments_user_scheme_created", "assessments", ["user_id", "scheme_id", "created_at"])

    op.create_table(
        "document_chunks", _id(), _created(),
        _fk("document_version_id", "document_versions.id", "CASCADE", nullable=False, index=True),
        _fk("scheme_id", "schemes.id", "SET NULL", index=True),
        sa.Column("chunk_index", sa.Integer, nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("page_number", sa.Integer),
        sa.Column("page_end", sa.Integer),
        sa.Column("section_title", sa.String(500)),
        sa.Column("token_count", sa.Integer, server_default="0"),
        sa.Column("is_ocr", sa.Boolean, server_default=sa.false()),
        sa.Column("embedding", Vector(EMBEDDING_DIM)),
        sa.Column("embedding_model", sa.String(120)),
        sa.Column("tsv", pg.TSVECTOR, sa.Computed(
            "to_tsvector('simple', coalesce(section_title,'') || ' ' || text)", persisted=True)),
        sa.UniqueConstraint("document_version_id", "chunk_index", name="uq_chunk_version_index"),
    )
    op.create_index("ix_chunks_tsv", "document_chunks", ["tsv"], postgresql_using="gin")
    if EMBEDDING_DIM <= 2000:  # pgvector HNSW limit for vector type
        op.execute("CREATE INDEX ix_chunks_embedding ON document_chunks "
                   "USING hnsw (embedding vector_cosine_ops)")

    op.create_table(
        "policy_changes", _id(), _created(),
        _fk("scheme_id", "schemes.id", "CASCADE", index=True),
        _fk("old_version_id", "document_versions.id", "SET NULL"),
        _fk("new_version_id", "document_versions.id", "CASCADE", nullable=False),
        sa.Column("change_type", sa.String(24), nullable=False),
        sa.Column("summary", sa.Text, nullable=False),
        sa.Column("old_text", sa.Text),
        sa.Column("new_text", sa.Text),
        sa.Column("old_source_ref", sa.String(255)),
        sa.Column("new_source_ref", sa.String(255)),
        sa.Column("evidence_refs", pg.JSONB, server_default="[]"),
        sa.Column("impact_level", sa.String(10), server_default="UNKNOWN"),
        sa.Column("proposed_rule_change", pg.JSONB),
        sa.Column("status", sa.String(24), nullable=False, server_default="PENDING_REVIEW", index=True),
        _fk("reviewer_id", "users.id", "SET NULL"),
        sa.Column("review_notes", sa.Text),
        sa.Column("reviewed_at", TS),
        sa.Column("effective_from", TS),
        sa.Column("published_at", TS),
        _fk("published_rule_id", "scheme_rules.id", "SET NULL"),
        sa.Column("reassessment_status", sa.String(24)),
    )
    op.create_table(
        "saved_schemes", _id(), _created(),
        _fk("user_id", "users.id", "CASCADE", nullable=False, index=True),
        _fk("scheme_id", "schemes.id", "CASCADE", nullable=False),
        sa.UniqueConstraint("user_id", "scheme_id", name="uq_saved_user_scheme"),
    )
    op.create_table(
        "chat_sessions", _id(), _created(),
        _fk("user_id", "users.id", "CASCADE", nullable=False, index=True),
        _fk("scheme_id", "schemes.id", "SET NULL"),
        sa.Column("title", sa.String(200), server_default="New conversation"),
        sa.Column("updated_at", TS, server_default=sa.text("now()")),
    )
    op.create_table(
        "chat_messages", _id(), _created(),
        _fk("session_id", "chat_sessions.id", "CASCADE", nullable=False, index=True),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("citations_json", pg.JSONB, server_default="[]"),
        sa.Column("grounded", sa.Boolean),
        sa.Column("model_name", sa.String(120)),
        sa.Column("feedback", sa.String(16)),
    )
    op.create_table(
        "ingestion_jobs", _id(), _created(),
        _fk("document_version_id", "document_versions.id", "CASCADE", index=True),
        sa.Column("job_type", sa.String(20), server_default="INGEST"),
        sa.Column("payload", pg.JSONB, server_default="{}"),
        sa.Column("status", sa.String(20), nullable=False, server_default="QUEUED", index=True),
        sa.Column("current_step", sa.String(40)),
        sa.Column("error_message", sa.Text),
        sa.Column("attempts", sa.Integer, server_default="0"),
        sa.Column("started_at", TS),
        sa.Column("finished_at", TS),
    )
    op.create_table(
        "audit_logs", _id(), _created(),
        _fk("actor_id", "users.id", "SET NULL", index=True),
        sa.Column("action", sa.String(64), nullable=False, index=True),
        sa.Column("target_type", sa.String(40), nullable=False),
        sa.Column("target_id", sa.String(64)),
        sa.Column("metadata_json", pg.JSONB, server_default="{}"),
    )
    op.create_index("ix_audit_created", "audit_logs", ["created_at"])


def downgrade() -> None:
    for table in ["audit_logs", "ingestion_jobs", "chat_messages", "chat_sessions", "saved_schemes",
                  "policy_changes", "document_chunks", "assessments", "scheme_rules"]:
        op.drop_table(table)
    op.drop_constraint("fk_documents_current_version", "documents", type_="foreignkey")
    for table in ["document_versions", "documents", "schemes", "user_profiles", "refresh_tokens", "users"]:
        op.drop_table(table)
