import os
import pathlib
import tempfile

_db = pathlib.Path(tempfile.mkdtemp()) / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_db}"
os.environ["OLLAMA_BASE_URL"] = ""
os.environ["SECRET_KEY"] = "test-secret"
os.environ["ADMIN_EMAILS"] = "admin@example.com"
os.environ.setdefault("RATE_LIMIT_AI_PER_MIN", "1000")
os.environ.setdefault("RATE_LIMIT_EXEC_PER_MIN", "1000")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.rate_limit import reset_rate_limits  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _reset_limits():
    reset_rate_limits()


_counter = {"n": 0}


@pytest.fixture
def auth(client):
    _counter["n"] += 1
    email = f"student{_counter['n']}@example.com"
    r = client.post("/api/v1/auth/register", json={"full_name": "Test Student", "email": email,
                                                    "password": "secret123", "confirm_password": "secret123"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
