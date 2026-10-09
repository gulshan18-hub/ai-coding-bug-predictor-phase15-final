"""Shared pytest fixtures for the backend test suite."""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    """A TestClient wrapping the FastAPI app, for endpoint tests."""
    return TestClient(app)
