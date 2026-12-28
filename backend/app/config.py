"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
DEFAULT_DATA_DIR = BACKEND_ROOT / "data"


def _normalize_database_url(url: str) -> str:
    """Neon/Render often provide postgres:// — SQLAlchemy expects postgresql://."""
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://") :]
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ClinData Shield"
    app_version: str = "1.0.0"
    environment: str = "development"
    demo_mode: bool = True

    database_url: str = f"sqlite:///{(DEFAULT_DATA_DIR / 'clindata_shield.db').as_posix()}"
    data_directory: str = str(DEFAULT_DATA_DIR)

    llm_provider: str = "none"  # none | openai | anthropic
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    langsmith_tracing: bool = False
    langsmith_api_key: str = ""

    pseudonymization_key: str = "clindata-shield-demo-key-change-me"
    # Include Vercel preview/production hosts via comma list; use * for open demo
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    )

    query_version: str = "metformin_hba1c_v1"
    max_upload_mb: int = 512  # env: MAX_UPLOAD_MB

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_db_url(cls, value: object) -> object:
        if isinstance(value, str):
            return _normalize_database_url(value)
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def data_dir(self) -> Path:
        path = Path(self.data_directory)
        if not path.is_absolute():
            # Resolve relative to backend root for Render (rootDir=backend)
            path = (BACKEND_ROOT / path).resolve()
        else:
            path = path.resolve()
        path.mkdir(parents=True, exist_ok=True)
        (path / "raw").mkdir(exist_ok=True)
        (path / "processed").mkdir(exist_ok=True)
        (path / "sample").mkdir(exist_ok=True)
        (path / "reports").mkdir(exist_ok=True)
        return path

    @property
    def llm_available(self) -> bool:
        return bool(self.llm_api_key) and self.llm_provider.lower() not in {"", "none", "demo"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
