# Architecture

```
Browser (React SPA) ──/api/v1──► FastAPI ──► services ──► PostgreSQL (+pgvector, tsvector)
                                     │            │
                                     │            ├─ eligibility/  deterministic rules engine (pure Python)
                                     │            ├─ rag/          extraction, chunking, embeddings, retrieval, citations
                                     │            ├─ policy/       version diff + rule-edit proposals
                                     │            └─ workflows/    LangGraph: ingestion, policy-change detection
                                     └─ job worker (inline thread or separate process) runs INGEST / REASSESS jobs
```

| Module | Responsibility | Key files |
|---|---|---|
| Auth | Argon2id passwords, 15-min JWT access token, rotating httpOnly refresh cookie stored hashed | `core/security.py`, `services/auth_service.py` |
| Profile | Immutable profile versions; consent timestamp | `services/profile_service.py` |
| Eligibility | Facts from profile → evaluate rule JSON → PASS/FAIL/UNKNOWN/NOT_APPLICABLE → status | `eligibility/*` |
| Assessments | Snapshot per (user, scheme, profile version, rule version); never updated | `services/assessment_service.py` |
| Documents | Upload validation, SHA-256 dedupe, immutable original, review/approval, archive | `services/document_service.py` |
| Ingestion | extract → clean → chunk → embed → index → suggest → compare → NEEDS_REVIEW | `workflows/document_ingestion_graph.py` |
| RAG | Hybrid retrieval (vector + keyword, RRF) over **approved current** versions; citation validation | `rag/*`, `services/chat_service.py` |
| Policy | Diff old/new approved text, classify, impact, propose rule edit; review → publish → reassess | `policy/diff.py`, `workflows/policy_change_graph.py`, `services/policy_service.py` |
| Audit | Row in the same transaction as each important change | `services/audit_service.py` |

Design rules carried from the spec: the LLM never decides eligibility; nothing extracted or detected becomes live
without an admin; every version (profile, rule, document, assessment) is kept.
