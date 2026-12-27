"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = ROOT_DIR / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ClinData Shield"
    app_version: str = "1.0.0"
    environment: str = "development"
    demo_mode: bool = True

    database_url: str = f"sqlite:///{ROOT_DIR / 'data' / 'clindata_shield.db'}"
    data_directory: str = str(DEFAULT_DATA_DIR)

    llm_provider: str = "none"  # none | openai | anthropic
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    langsmith_tracing: bool = False
    langsmith_api_key: str = ""

    pseudonymization_key: str = "clindata-shield-demo-key-change-me"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    query_version: str = "metformin_hba1c_v1"
    max_upload_mb: int = 512

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def data_dir(self) -> Path:
        path = Path(self.data_directory)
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
