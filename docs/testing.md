# Testing

| Suite | Command | Needs |
|---|---|---|
| Backend unit (engine E1–E4, operators, validator, chunking, cleaning, extraction, citations, RRF, policy diff set §15.4) | `cd backend && pytest tests/unit` | Python deps only |
| Backend API/integration (auth, access control, profile versions, E5–E7, rule publish, upload→ingest→approve→RAG, policy approve/reject/publish, audit) | `TEST_DATABASE_URL=… pytest tests/api` | Postgres + pgvector |
| Frontend components | `cd frontend && npm test` | npm install |
| Types / build | `npm run typecheck && npm run build` | npm install |
| End-to-end citizen journey | `npm run e2e` | running stack + `seed.demo` |

See PROJECT_PROGRESS.md for which of these have actually been executed.
