"""Shared API fixtures."""

import os

os.environ["APP_ENV"] = "test"
os.environ["DEMO_AUTH_ENABLED"] = "true"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import SessionFactory, engine
from app.main import app
from app.scripts.seed_demo import seed_demo


@pytest.fixture
def client() -> TestClient:
    """Return an isolated synchronous API client."""
    get_settings.cache_clear()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionFactory() as session:
        seed_demo(session)
    return TestClient(app)
