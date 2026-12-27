"""Shared pytest fixtures using an isolated temporary SQLite database."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.db.session import create_db_engine, init_db
from app.main import create_app
from sqlalchemy.orm import sessionmaker
from app.db.session import get_db


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        environment="test",
        openai_api_key=None,
        persist_raw_text=False,
        provider_backoff_base_seconds=0.0,
        provider_backoff_max_seconds=0.1,
        provider_max_retries=2,
        provider_timeout_seconds=1.0,
        provider_max_input_tokens_budget=100,
    )


@pytest.fixture()
def api_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_assessment.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_db_engine(db_url)
    init_db(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()

    app = create_app()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client

    engine.dispose()
    get_settings.cache_clear()
