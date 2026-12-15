import os, tempfile
_d = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_d}/test.db")
os.environ["MEDIA_DIR"] = f"{_d}/media"
os.environ["SECRET_KEY"] = "test-secret-not-for-production"
import pytest
from fastapi.testclient import TestClient
from app import providers, security
from app.db import Base, engine
from app.main import app


class FakeLLM(providers.LLM):
    name = "fake"
    def available(self): return False


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    security._RATE_BUCKETS.clear()
    security._LOGIN_FAILURES.clear()
    Base.metadata.drop_all(engine); Base.metadata.create_all(engine)
    monkeypatch.setattr(providers, "get_llm", lambda: FakeLLM())
    monkeypatch.setattr(providers, "grammar_issues", lambda t: None)
    yield


@pytest.fixture
def client(): return TestClient(app)


def make_user(client, email="c@example.com", role="candidate"):
    from app.db import SessionLocal
    from app.models import User
    from app.security import hash_password
    with SessionLocal() as db:
        db.add(User(email=email, hashed_password=hash_password("password123"), role=role, full_name=email)); db.commit()
    return login(client, email)


def login(client, email, pw="password123"):
    r = client.post("/api/auth/login", data={"username": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
