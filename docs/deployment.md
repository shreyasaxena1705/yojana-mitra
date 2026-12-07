# Deployment

1. Provision PostgreSQL 16 with pgvector; set `DATABASE_URL`.
2. Set secrets in the host's secret store: `APP_SECRET_KEY` (long random), `APP_ENV=production`, `COOKIE_SECURE=true`,
   LLM/embedding keys, `ALLOWED_ORIGINS`. Remove `FIRST_ADMIN_PASSWORD` after first login.
3. Backend container runs `alembic upgrade head` then uvicorn. Run at least one worker
   (`python -m app.workers.runner`, `JOBS_MODE=worker`); several are safe (SKIP LOCKED).
4. Mount persistent private storage at `UPLOAD_STORAGE_PATH`.
5. Serve the frontend (nginx config included) on the same origin as `/api`, behind HTTPS.
6. The built-in rate limiter is per-process; add proxy-level rate limiting when running several API processes.
7. Back up the database and upload volume together.
