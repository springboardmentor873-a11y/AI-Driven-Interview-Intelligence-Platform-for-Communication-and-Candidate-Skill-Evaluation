from getpass import getpass
from pwdlib import PasswordHash
from app.db.database import SessionLocal
from app.models.user import User

db = SessionLocal()

try:
    email = "23jj1a1267@jntuhcej.ac.in"

    existing = db.query(User).filter(User.email == email).first()

    if existing:
        print("ERROR: This email already exists. No account created.")
    else:
        password = getpass("Create Admin password (hidden): ")
        confirm = getpass("Confirm Admin password (hidden): ")

        if len(password) < 8:
            print("ERROR: Password must be at least 8 characters.")
        elif password != confirm:
            print("ERROR: Passwords do not match.")
        else:
            admin = User(
                full_name="Anayat Ahmmad Bhat",
                email=email,
                hashed_password=PasswordHash.recommended().hash(password),
                role="admin",
                is_verified=True,
            )
            db.add(admin)
            db.commit()
            print("SUCCESS: Admin account created.")

finally:
    db.close()
