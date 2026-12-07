# Database

PostgreSQL 16 with `vector` extension. UUID keys, `timestamptz` (UTC). Schema in
`backend/migrations/versions/0001_initial.py`; models in `backend/app/models/__init__.py`.

Tables (spec §10) plus `refresh_tokens` (revocable sessions). Notable choices:

- `user_profiles` — one **row per version** (`unique(user_id, profile_version)`); current = highest version.
- `scheme_rules` — `unique(scheme_id, version)`; statuses DRAFT → PENDING_REVIEW → APPROVED → SCHEDULED/ACTIVE → SUPERSEDED, or REJECTED.
- `assessments` — immutable snapshots with `profile_version`, `rule_id`, `rule_version`, full explanation JSONB.
- `document_versions` — `unique(document_id, checksum)`; any re-upload of a known checksum is refused (409).
- `document_chunks` — `embedding vector(EMBEDDING_DIM)` with HNSW cosine index; generated `tsv` column with GIN index.
- `documents.current_version_id` — the single approved version used for answers.
- Deletes: schemes/documents are archived, not deleted; history tables use RESTRICT / SET NULL.

Migrations: `alembic revision --autogenerate -m "…"`, review the file, commit it, `alembic upgrade head`.
