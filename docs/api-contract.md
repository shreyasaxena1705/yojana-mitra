# API contract

Base path `/api/v1`. JSON, snake_case, UTC ISO-8601 timestamps. Live OpenAPI: `/docs` (non-production).

Success: `{"data": …, "meta": {"request_id": "…"}}` · Lists: `data = {items, page, page_size, total}`
Error: `{"error": {"code", "message", "details": [{"field","issue"}], "request_id"}}`

| Method | Path | Access |
|---|---|---|
| POST | /auth/register, /auth/login | public (rate-limited) |
| POST | /auth/refresh | refresh cookie |
| POST | /auth/logout | user |
| POST | /auth/forgot-password | public (email not configured; never reveals accounts) |
| GET, PATCH | /me | user |
| POST | /me/password, /me/deletion-request | user |
| GET, PUT, DELETE | /me/profile | user (DELETE = withdraw consent) |
| GET | /me/dashboard | user |
| POST | /me/assessments/refresh | user |
| GET | /me/assessments[?history=true&scheme_id=], /me/assessments/{id} | owner (404 for others) |
| GET | /schemes, /schemes/{id}, /schemes/{id}/sources | public; adds assessment when signed in |
| GET, POST, DELETE | /me/saved-schemes[/{scheme_id}] | user |
| POST, GET | /chat/sessions | user |
| GET, POST | /chat/sessions/{id}/messages | owner |
| DELETE | /chat/sessions/{id} | owner |
| POST | /chat/messages/{id}/feedback | owner |
| GET | /meta/vocab, /meta/status | public |
| GET, POST / GET, PATCH | /admin/schemes / /admin/schemes/{id} | staff read; admin write |
| POST | /admin/schemes/{id}/rules | staff |
| PUT · POST | /admin/rules/{id} · /submit | staff |
| POST | /admin/rules/{id}/review, /publish | admin |
| POST · GET | /admin/rules/test · /admin/rules | staff |
| POST, GET | /admin/documents (multipart upload → 202) | staff |
| GET, DELETE | /admin/documents/{id} | staff / admin (archive) |
| GET · POST | /admin/document-versions/{id} · /review | staff · admin |
| POST | /admin/documents/{version_id}/reprocess | staff |
| GET | /admin/jobs[/{id}] | staff |
| GET | /admin/policy-changes[/{id}] | staff |
| POST | /admin/policy-changes/{id}/review | staff; HIGH/UNKNOWN impact approval needs admin |
| POST | /admin/policy-changes/{id}/publish | admin |
| GET | /admin/audit-logs, /admin/users | admin |
| PATCH | /admin/users/{id}/role | admin |
| GET | /admin/overview | staff |

Deviation noted: the spec's `/admin/documents/{id}/reprocess` takes the **document version** id, because
retries happen per version.
