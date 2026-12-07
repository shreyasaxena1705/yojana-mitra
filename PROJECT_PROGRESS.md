# PROJECT_PROGRESS

Last updated: 2026-12-07 (session 1). Read this first when continuing; do not rebuild working modules.

## Current phase
Phases 1–8 **written**; Phase 9 (verification on a full environment) **started**; Phase 10 docs/Docker written.
The code was written in a sandbox that had no network installs, no PostgreSQL server, and no React/Vite/Tailwind
packages, so large parts have **not been executed yet**. The next session must run the full stack first.

## Verification status (honest)

| Check | Status |
|---|---|
| Backend unit tests (`pytest tests/unit`) | **Ran: 68 passed** — engine E1–E4 + edge cases, validator, operators, chunking, cleaning, PDF extraction (pypdf path), citations, RRF, policy-diff set |
| Pydantic schemas (profile, scheme) | Smoke-tested |
| All backend modules compile (`py_compile`) | **Passed** |
| Demo PDFs → extract → chunk → diff → rule proposal | **Ran**; income change detected as HIGH with 250,000 → 300,000 proposal |
| Backend API/integration tests (`tests/api`, needs Postgres) | **Written, not run** (FastAPI/SQLAlchemy/Postgres unavailable in sandbox) |
| Alembic migration 0001 against real Postgres | **Not run** |
| LangGraph graphs, LangChain model calls | **Not run** (packages unavailable); sequential fallback path is the same node functions |
| PyMuPDF + Tesseract OCR path | **Not run** (pypdf fallback tested) |
| Frontend bundle (esbuild, syntax + imports) | **Passed** |
| Frontend `tsc` type check | **Not run** (no @types/react in sandbox) |
| Frontend visual check | Rendered with a router stub + mocked API + compiled Tailwind: landing, dashboard, scheme detail (desktop + mobile), scheme list, policy-change review — no console errors |
| Vitest component tests, Playwright e2e | **Written, not run** |
| `docker compose up` | **Not run** |

## Completed features (code present)
- Auth: register/login/refresh rotation/logout, Argon2id, rate limits, generic login errors, first-admin bootstrap, roles CITIZEN / CONTENT_MANAGER / ADMIN.
- Profile: multi-step wizard with local draft resume, review step, consent; immutable profile versions; withdraw consent; account rename, password change, deletion request.
- Schemes: catalogue with search/filters/sort/pagination, detail page with ledger, sources, documents, steps, save/unsave; demo badge.
- Eligibility engine + assessment snapshots, auto re-check on profile save and on rule publish (REASSESS job), scheduled rules promoted by the worker.
- Dashboard: completion, grouped results, recently updated, saved.
- Documents: upload validation, checksum dedupe, ingestion graph, OCR fallback, suggestions, review/approve/reject, reprocess, archive, job status polling.
- RAG chat: sessions, hybrid retrieval on approved versions only, citation validation, honest no-LLM mode, sensitive-data warning, feedback.
- Rules: editor with JSON validation, test profiles, draft → submit → approve → publish (now or scheduled).
- Policy changes: deterministic diff, impact, proposed rule edit, side-by-side review, edit-before-approve, reject with reason, publish → new rule version → reassessment.
- Admin overview, audit log with filters, user role management. Audit rows for all important actions.
- Docker compose (pgvector, backend, worker, nginx frontend), `.env.example`, README, docs/, ADRs.

## Design update (session 1, later)
Landing page and dashboard redesigned around a passbook/register motif: ruled-paper hero with hand-tilted stamps, bilingual Hindi/English logo and headline, a "what we ask and why" section, dashboard summary sentence + tabs + register rows. Checked by screenshot only.

## Known issues / gaps
1. Nothing above marked "not run" is proven; expect small fixes on first run (imports, LangGraph API version, Tailwind class names).
2. No real, verified schemes are included (by design). Pilot list of 20–40 schemes still to be chosen and verified (spec §1.4, §21).
3. Password reset by email is not implemented (endpoint answers honestly that email is not configured).
4. Account purge after deletion request is not implemented (docs/privacy.md).
5. RAG evaluation set (50–100 questions, spec §15.3) not created — needs real approved documents.
6. Rate limiter is in-process only. No reranker. Approver ≠ author is not enforced for rules.
7. Official web-page (URL) ingestion is not implemented; PDFs only.
8. Scheme-detail actions (Save / Ask) sit at the bottom on mobile; consider moving them up.

## Commands
```
docker compose up -d db
cd backend && pip install -r requirements.txt && alembic upgrade head && python -m seed.demo --pdfs && uvicorn app.main:app --reload
cd backend && pytest tests/unit && TEST_DATABASE_URL=postgresql+psycopg://yojana:yojana@localhost:5432/yojana_test pytest tests/api
cd frontend && npm install && npm run typecheck && npm test && npm run build && npm run dev
```

## Exact next steps
1. `docker compose up -d db`, install backend deps, `alembic upgrade head`; fix anything the migration reports.
2. Run `pytest tests/api`; fix failures (most likely spots: `job_service.run_job`, LangGraph invoke, multipart upload).
3. `npm install && npm run typecheck && npm test && npm run build`; fix type errors.
4. Full stack + `seed.demo --pdfs`; walk Appendix A demo journey manually, then `npm run e2e`.
5. Configure a real LLM + embedding model; re-embed; build the RAG evaluation question set.
6. Team + guide pick and verify pilot schemes; enter them via admin screens.
7. Implement items 3, 4, 7 from Known issues if the guide requires them.
