"""Application settings, loaded from environment variables (see .env.example)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_secret_key: str = "change_me"
    database_url: str = "postgresql+psycopg://yojana:yojana@localhost:5432/yojana_mitra"

    access_token_minutes: int = 15
    refresh_token_days: int = 7
    cookie_secure: bool = False  # set true in production (HTTPS)

    # LLM / embeddings. Provider "none" disables generation honestly; it is never faked.
    llm_provider: str = "none"  # openai | anthropic | none
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""  # optional, for OpenAI-compatible endpoints
    embedding_provider: str = "local_hash"  # openai | local_hash
    embedding_api_key: str = ""
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 1536

    upload_storage_path: str = "./storage/uploads"
    max_upload_mb: int = 20
    allowed_origins: str = "http://localhost:5173"

    # Background jobs: "inline" runs jobs in-process after the response; "worker" leaves
    # them QUEUED for `python -m app.workers.runner`.
    jobs_mode: str = "inline"

    ocr_min_chars_per_page: int = 40
    chunk_target_tokens: int = 650
    chunk_overlap_tokens: int = 100
    retrieval_top_k: int = 12
    answer_context_k: int = 5

    first_admin_email: str = ""
    first_admin_password: str = ""

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.is_production and s.app_secret_key in ("", "change_me"):
        raise RuntimeError("APP_SECRET_KEY must be set in production")
    return s


settings = get_settings()
