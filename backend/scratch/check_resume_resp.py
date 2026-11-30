import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.main import app
from app.core.security import create_access_token
from app.models.user import User
from app.database.database import SessionLocal

db = SessionLocal()
u = db.query(User).filter(User.email == "candidate@smarthire.ai").first()
t = create_access_token(str(u.id), u.role)
c = TestClient(app)
r = c.get("/api/v1/resumes/my-resumes", headers={"Authorization": f"Bearer {t}"})
print("STATUS:", r.status_code)
print("DATA:", r.json())

