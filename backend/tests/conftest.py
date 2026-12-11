from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

os.environ["INTENTMIRROR_LLM_PROVIDER"] = "mock"

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture
def client() -> TestClient:
    settings = Settings(
        environment="test",
        llm_provider="mock",
        allow_heuristic_fallback=True,
        # Tests must not depend on public network endpoints.
        free_assistant_enabled=False,
        translation_enabled=False,
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client
