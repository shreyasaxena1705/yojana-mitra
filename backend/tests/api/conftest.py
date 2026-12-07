"""API/integration tests against a real PostgreSQL + pgvector database.

    docker compose up -d db
    TEST_DATABASE_URL=postgresql+psycopg://yojana:yojana@localhost:5432/yojana_test pytest tests/api

The whole package is skipped when TEST_DATABASE_URL is not set. The database is wiped.
"""
import os
import tempfile

import pytest

TEST_DB = os.getenv("TEST_DATABASE_URL")
if not TEST_DB:
    pytest.skip("TEST_DATABASE_URL not set; skipping database tests", allow_module_level=True)

os.environ.update({"DATABASE_URL": TEST_DB, "JOBS_MODE": "worker", "LLM_PROVIDER": "none",
                   "EMBEDDING_PROVIDER": "local_hash", "EMBEDDING_DIM": "256",
                   "UPLOAD_STORAGE_PATH": tempfile.mkdtemp(prefix="ym-uploads-"),
                   "APP_SECRET_KEY": "test-secret", "FIRST_ADMIN_EMAIL": "", "FIRST_ADMIN_PASSWORD": ""})

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.ratelimit import reset_rate_limits  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import IngestionJob, Scheme, SchemeRule, User  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))


@pytest.fixture(scope="session", autouse=True)
def migrate():
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    cfg = Config(os.path.join(HERE, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(HERE, "migrations"))
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def clean_db():
    yield
    reset_rate_limits()
    with engine.begin() as c:
        tables = c.execute(text("SELECT tablename FROM pg_tables WHERE schemaname='public' "
                                "AND tablename <> 'alembic_version'")).scalars().all()
        c.execute(text("TRUNCATE " + ", ".join(f'"{t}"' for t in tables) + " RESTART IDENTITY CASCADE"))


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def register(client, email="citizen@example.com", password="Passw0rd!x", name="Test Citizen"):
    r = client.post("/api/v1/auth/register", json={"name": name, "email": email, "password": password,
                                                   "confirm_password": password})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


def make_staff(client, role="ADMIN", email="admin@example.com", password="Adm1nPass!"):
    with SessionLocal() as db:
        db.add(User(email=email, display_name="Admin", role=role, password_hash=hash_password(password)))
        db.commit()
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


def make_scheme(code="TEST_SCHEME", rule=None, scope=("MP",), status="ACTIVE"):
    """Fictional scheme for tests only."""
    rule = rule or {"logic": "AND", "conditions": [
        {"id": "age_min", "field": "age_years", "operator": "GTE", "value": 18},
        {"id": "income_limit", "field": "annual_family_income", "operator": "LTE", "value": 250000}]}
    with SessionLocal() as db:
        s = Scheme(scheme_code=code, name=f"Test {code}", department="Test Department", government_level="STATE",
                   state_scope=list(scope), category="EDUCATION", status=status, is_demo=True)
        db.add(s)
        db.flush()
        db.add(SchemeRule(scheme_id=s.id, version=1, rule_json={**rule, "rule_version": 1}, status="ACTIVE"))
        db.commit()
        return str(s.id)


def run_jobs():
    from app.services.job_service import claim_next, run_job
    with SessionLocal() as db:
        while job := claim_next(db):
            run_job(db, job)
        return db.query(IngestionJob).all()


PROFILE = {"full_name": "Test Citizen", "date_of_birth": "2001-05-14", "state_code": "MP",
           "annual_family_income_band": "100000_200000", "occupation_code": "STUDENT",
           "consent_for_matching": True}
