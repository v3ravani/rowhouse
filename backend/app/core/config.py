"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Typed configuration for the Rowhouse backend."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = "development"
    app_name: str = "Rowhouse"
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000

    database_url: str = "sqlite:///./rowhouse.db"
    storage_dir: str = "./storage"

    max_upload_mb: int = Field(default=50, ge=1, le=500)
    max_dataset_rows: int = Field(default=100_000, ge=100, le=2_000_000)

    adaption_api_key: str = ""
    adaption_model: str = ""
    adaption_timeout_seconds: int = Field(default=60, ge=5, le=300)

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_storage_dir(self) -> Path:
        raw = Path(self.storage_dir)
        path = raw if raw.is_absolute() else (BACKEND_DIR / raw).resolve()
        return path

    @property
    def resolved_database_url(self) -> str:
        prefix = "sqlite:///"
        if self.database_url.startswith(prefix) and self.database_url != "sqlite:///:memory:":
            raw_path = self.database_url[len(prefix) :]
            db_path = Path(raw_path)
            if not db_path.is_absolute():
                resolved = (BACKEND_DIR / db_path).resolve()
                return f"sqlite:///{resolved.as_posix()}"
        return self.database_url

    @property
    def samples_dir(self) -> Path:
        return (PROJECT_ROOT / "samples").resolve()

    def ensure_storage_dirs(self) -> None:
        base = self.resolved_storage_dir
        for sub in ("originals", "versions", "exports", "temporary"):
            (base / sub).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    settings = Settings()
    settings.ensure_storage_dirs()
    return settings
