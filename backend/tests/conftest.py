"""Test fixtures: isolated SQLite database and upload folder per test session."""
import os
import tempfile

import pytest

_tmp = tempfile.mkdtemp()
os.environ["LEXIS_DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["LEXIS_UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ["LEXIS_LANGUAGETOOL_URL"] = ""
# Never call the real AI provider from tests, even if backend/.env holds a key.
os.environ["SARVAM_API_KEY"] = ""
os.environ["OPENALEX_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def auth_headers(client: TestClient) -> dict:
    import uuid
    email = f"user-{uuid.uuid4().hex[:8]}@example.com"
    resp = client.post("/api/auth/register", json={"email": email, "full_name": "Test", "password": "password123"})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}
