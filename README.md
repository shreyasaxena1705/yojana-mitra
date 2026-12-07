# Yojana Mitra

AI-assisted government scheme discovery and eligibility guidance. A citizen fills in a profile once; a
**deterministic Python rules engine** checks it against each scheme's published, versioned rules and explains
every condition (✓ / ✕ / ?). An assistant answers questions **only from approved official documents**, with page
citations. Admins upload official PDFs, review extracted text, manage rules, and approve detected policy changes
before anything goes live.

> Guidance only. Yojana Mitra does not submit applications and cannot guarantee approval or payment of any benefit.

Built from *Yojana Mitra – Developer Implementation Specification V2*. Current state: see
[`PROJECT_PROGRESS.md`](PROJECT_PROGRESS.md).

## Stack

| Layer | Choice |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS v4, React Router 7 |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic |
| Database | PostgreSQL 16 + pgvector (vectors) + built-in full-text search (keywords) |
| Documents | PyMuPDF (text), Tesseract OCR per scanned page (eng + hin), pypdf fallback |
| AI | LangChain chat/embedding wrappers (OpenAI or Anthropic), LangGraph for the ingestion and policy-change workflows |
| Jobs | DB-backed queue (`ingestion_jobs`, `SELECT … FOR UPDATE SKIP LOCKED`), in-process or separate worker |
| Tests | pytest (unit + API/integration on real Postgres), Vitest + Testing Library, Playwright |

## Quick start (Docker)

```bash
cp .env.example .env              # set APP_SECRET_KEY and FIRST_ADMIN_* at minimum
docker compose up --build -d      # db, backend (runs migrations), worker, frontend
# load 12 verified Indian government schemes + approved official summary PDFs:
docker compose exec backend python -m seed.real_schemes
```

- App: http://localhost:8080 — API docs (dev only): http://localhost:8000/docs
- Sign in with `FIRST_ADMIN_EMAIL` / `FIRST_ADMIN_PASSWORD` to reach `/admin`.
- Bilingual support: choose **English** or **हिन्दी** when creating an account, from the top bar toggle, or in Account settings.

## Local development

```bash
# database
docker compose up -d db

# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env           # DATABASE_URL points at localhost:5432
alembic upgrade head
python -m seed.real_schemes      # loads 12 verified central/state schemes + official summaries
uvicorn app.main:app --reload     # http://localhost:8000

# frontend (second terminal)
cd frontend
npm install
npm run dev                       # http://localhost:5173 (proxies /api to :8000)
```

With `JOBS_MODE=inline` (default in `.env.example`) the API runs document jobs itself. With `JOBS_MODE=worker`,
also run `python -m app.workers.runner`.

## Configuring AI providers

| Variable | Values | Notes |
|---|---|---|
| `LLM_PROVIDER` | `openai`, `anthropic`, `none` | `none` = no generated answers; the assistant shows the most relevant approved passages and says generation is off. It never fakes an answer. |
| `LLM_API_KEY`, `LLM_MODEL` | provider key / model id | Temperature is fixed at 0. `LLM_BASE_URL` for OpenAI-compatible endpoints. |
| `EMBEDDING_PROVIDER` | `openai`, `local_hash` | `local_hash` runs offline but is lexical, not semantic. Use a real model for the pilot evaluation. |
| `EMBEDDING_MODEL`, `EMBEDDING_DIM` | e.g. `text-embedding-3-small`, `1536` | The vector column is created with this dimension by migration 0001. Changing it later needs a new migration and re-embedding. |

Keys stay on the server. Never commit `.env`.

## Tests

```bash
cd backend
pytest tests/unit                                   # no database needed
TEST_DATABASE_URL=postgresql+psycopg://yojana:yojana@localhost:5432/yojana_test pytest tests/api
cd ../frontend
npm run typecheck && npm test && npm run build
npm run e2e                                         # against a running stack with demo data
```

`tests/api` wipes the `yojana_test` database (created automatically by the compose `db` service).

## Repository layout

```
backend/   app/{api/v1,core,db,models,schemas,services,eligibility,rag,policy,workflows,workers}
           migrations/  seed/  tests/{unit,api}
frontend/  src/{app,components,features,services,hooks,types,utils,styles}  tests/  e2e/
docs/      architecture, API, database, rules, RAG, policy review, testing, deployment, privacy, decisions/
```

## Scheme data

- `seed/real_schemes.py` loads 12 verified central & state Indian government schemes (PM-KISAN, PM-USP Scholarship, AB PM-JAY, PMAY-U 2.0, PMAY-G, PMMY Mudra, PM Vishwakarma, Atal Pension Yojana, PMMVY, Ladli Behna MP, PMKVY, PMJDY) along with their active rules and approved summary PDFs for the RAG assistant.
- `seed/demo.py` is kept for test fixtures (`demo_docs/*.pdf`) and optional fictional demo data (`[DEMO]` badge).
- Additional schemes and official PDFs can be added through `/admin` using the checklist in [`docs/admin-policy-review.md`](docs/admin-policy-review.md).

## Team

Shraddha Awasthi, Shreya Saxena, Vivek Prajapati. Guide: Dr. Vivek Uprit (HOD, CSE).
