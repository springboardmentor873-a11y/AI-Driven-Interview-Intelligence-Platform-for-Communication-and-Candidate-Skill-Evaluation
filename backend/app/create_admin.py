"""Bootstrap the first admin: ADMIN_EMAIL=... ADMIN_PASSWORD=... python -m app.create_admin (no credentials in code)."""
import os, sys
from sqlalchemy import select
from .db import SessionLocal
from .models import User
from .security import hash_password

email, pw = os.environ.get("ADMIN_EMAIL"), os.environ.get("ADMIN_PASSWORD")
if not email or not pw or len(pw) < 8: sys.exit("Set ADMIN_EMAIL and ADMIN_PASSWORD (>=8 chars)")
with SessionLocal() as db:
    if db.scalar(select(User).where(User.email == email.lower())): sys.exit("Admin already exists")
    db.add(User(email=email.lower(), hashed_password=hash_password(pw), full_name="Administrator", role="admin")); db.commit()
    print("Admin created")
