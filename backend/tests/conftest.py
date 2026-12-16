import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ.update({
    "RATE_LIMIT_AUTH": "1000/60", "RATE_LIMIT_AI": "1000/60", "RUN_SCHEDULER": "false", "RUN_WORKER": "false",
    "UPLOAD_DIR": f"{_tmp}/uploads", "LLM_PROVIDER": "offline", "OPENAI_API_KEY": "", "ANTHROPIC_API_KEY": "",
    "GROQ_API_KEY": "", "OLLAMA_URL": "", "SEED_DEMO": "false", "WHISPER_DOWNLOAD": "false",
    "STT_ORDER": "local,hosted,browser", "APP_URL": "http://testserver",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def staff_tokens(client):
    from app.database import SessionLocal
    from app.models import User
    from app.security import hash_password

    with SessionLocal() as db:
        if not db.query(User).filter(User.email == "recruiter@smarthire.ai").first():
            db.add(User(email="recruiter@smarthire.ai", name="Demo Recruiter", role="recruiter",
                        hashed_password=hash_password("Recruiter@123")))
            db.commit()
    rt = client.post("/api/auth/login", json={"email": "recruiter@smarthire.ai", "password": "Recruiter@123"}).json()["access_token"]
    at = client.post("/api/auth/login", json={"email": "admin@smarthire.ai", "password": "Admin@123"}).json()["access_token"]
    return {"recruiter": rt, "admin": at}
