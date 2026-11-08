"""Pytest configuration and shared test fixtures."""

import os

import pytest
from fastapi.testclient import TestClient

# Ensure test suite runs offline with fake LLM mode
os.environ["LLM_MODE"] = "fake"

from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    """Fixture providing a FastAPI TestClient."""
    app = create_app()
    return TestClient(app)
