"""Isolated test fixtures using temporary SQLite databases and storage directories."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_engine, reset_db_state
from app.main import create_app


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[Path, None, None]:
    db_file = tmp_path / "test_rowhouse.db"
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("ADAPTION_API_KEY", "")
    monkeypatch.setenv("ADAPTION_MODEL", "")
    monkeypatch.setenv("MAX_UPLOAD_MB", "5")
    monkeypatch.setenv("MAX_DATASET_ROWS", "10000")

    get_settings.cache_clear()
    reset_db_state()
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    yield tmp_path
    reset_db_state()
    get_settings.cache_clear()


@pytest.fixture()
def client(isolated_env: Path) -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
