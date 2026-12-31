import os
import sys
import uuid

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import SessionLocal, init_db
from app.models.user import User, UserRole, AccountStatus
from app.models.session import UserSession
from app.models.role_audit import RoleChangeAuditLog
from app.models.notification import Notification
from app.core.security import hash_password, create_access_token


def login(client: TestClient, email: str, password: str):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def main():
    init_db()
    client = TestClient(app)
    db = SessionLocal()
    created_ids = []
    passed = []
    failed = []

    def check(name: str, cond: bool, detail: str = ""):
        if cond:
            print(f"[PASS] {name}")
            passed.append(name)
        else:
            print(f"[FAIL] {name} -- {detail}")
            failed.append((name, detail))

    try:
        suffix = uuid.uuid4().hex[:8]
        pwd = "RbacTestPass123!"

        # Seeded admin
        admin_login = login(client, "admin@smarthire.ai", "AdminPass123!")
        check("Admin login succeeds", admin_login.status_code == 200, admin_login.text)
        admin_id = admin_login.json()["user"]["id"]
        admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

        # Seeded candidate & recruiter
        cand_login = login(client, "candidate@smarthire.ai", "CandidatePass123!")
        cand_id = cand_login.json()["user"]["id"]
        cand_headers = {"Authorization": f"Bearer {cand_login.json()['access_token']}"}

        rec_login = login(client, "recruiter@techcorp.com", "RecruiterPass123!")
        rec_id = rec_login.json()["user"]["id"]
        rec_headers = {"Authorization": f"Bearer {rec_login.json()['access_token']}"}

        # Create a dedicated test user starting as Candidate
        test_email = f"rbac_user_{suffix}@example.com"
        user = User(
            full_name=f"RBAC User {suffix}",
            email=test_email,
            hashed_password=hash_password(pwd),
            role=UserRole.CANDIDATE.value,
            account_status=AccountStatus.ACTIVE.value,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        created_ids.append(user.id)

        # Baseline login as Candidate
        u_login1 = login(client, test_email, pwd)
        old_cand_token = u_login1.json()["access_token"]
        old_cand_headers = {"Authorization": f"Bearer {old_cand_token}"}
        check(
            "Baseline Candidate has candidate-profile access (200)",
            client.get("/api/v1/users/me/candidate-profile", headers=old_cand_headers).status_code == 200,
        )
        check(
            "Baseline Candidate denied recruiter-profile access (403)",
            client.get("/api/v1/users/me/recruiter-profile", headers=old_cand_headers).status_code == 403,
        )

        # ==============================================================
        # TEST CASE 1: Admin changes Candidate -> Recruiter
        # ==============================================================
        print("\n--- TEST CASE 1: Candidate -> Recruiter ---")
        tc1 = client.patch(
            f"/api/v1/users/admin/users/{user.id}/role",
            json={"role": "recruiter"},
            headers=admin_headers,
        )
        check("TC1: Admin updates role to recruiter (200)", tc1.status_code == 200 and tc1.json()["role"] == "recruiter", tc1.text)

        db.expire_all()
        db_user = db.query(User).filter(User.id == user.id).first()
        check("TC1: Database role persisted as recruiter", db_user.role == "recruiter", db_user.role)

        check(
            "TC1: Old Candidate session revoked immediately (401)",
            client.get("/api/v1/users/me/candidate-profile", headers=old_cand_headers).status_code == 401,
        )

        # Re-login to refresh authentication
        u_login2 = login(client, test_email, pwd)
        new_rec_role = u_login2.json()["user"]["role"]
        new_rec_headers = {"Authorization": f"Bearer {u_login2.json()['access_token']}"}
        check("TC1: Refreshed login returns role='recruiter' for dashboard redirect", new_rec_role == "recruiter", new_rec_role)
        check(
            "TC1: Candidate permissions revoked after refresh (403)",
            client.get("/api/v1/users/me/candidate-profile", headers=new_rec_headers).status_code == 403,
        )
        check(
            "TC1: Recruiter permissions available (recruiter-profile 200)",
            client.get("/api/v1/users/me/recruiter-profile", headers=new_rec_headers).status_code == 200,
        )
        check(
            "TC1: Recruiter permissions available (list candidates 200)",
            client.get("/api/v1/users/candidates", headers=new_rec_headers).status_code == 200,
        )

        # ==============================================================
        # TEST CASE 2: Admin changes Recruiter -> Candidate
        # ==============================================================
        print("\n--- TEST CASE 2: Recruiter -> Candidate ---")
        tc2 = client.patch(
            f"/api/v1/users/admin/users/{user.id}/role",
            json={"role": "candidate"},
            headers=admin_headers,
        )
        check("TC2: Admin updates role to candidate (200)", tc2.status_code == 200 and tc2.json()["role"] == "candidate", tc2.text)

        db.expire_all()
        db_user = db.query(User).filter(User.id == user.id).first()
        check("TC2: Database role persisted as candidate", db_user.role == "candidate", db_user.role)

        check(
            "TC2: Old Recruiter session revoked immediately (401)",
            client.get("/api/v1/users/me/recruiter-profile", headers=new_rec_headers).status_code == 401,
        )

        u_login3 = login(client, test_email, pwd)
        new_cand_role = u_login3.json()["user"]["role"]
        new_cand_headers = {"Authorization": f"Bearer {u_login3.json()['access_token']}"}
        check("TC2: Refreshed login returns role='candidate'", new_cand_role == "candidate", new_cand_role)
        check(
            "TC2: Recruiter permissions revoked (recruiter-profile 403)",
            client.get("/api/v1/users/me/recruiter-profile", headers=new_cand_headers).status_code == 403,
        )
        check(
            "TC2: Recruiter permissions revoked (list candidates 403)",
            client.get("/api/v1/users/candidates", headers=new_cand_headers).status_code == 403,
        )
        check(
            "TC2: Candidate permissions restored (candidate-profile 200)",
            client.get("/api/v1/users/me/candidate-profile", headers=new_cand_headers).status_code == 200,
        )

        # ==============================================================
        # TEST CASE 3: Candidate attempts to access Admin User Management
        # ==============================================================
        print("\n--- TEST CASE 3: Candidate -> Admin User Management ---")
        check(
            "TC3: Candidate denied GET /admin/users (403)",
            client.get("/api/v1/users/admin/users", headers=cand_headers).status_code == 403,
        )
        check(
            "TC3: Candidate denied GET /admin/stats (403)",
            client.get("/api/v1/users/admin/stats", headers=cand_headers).status_code == 403,
        )
        check(
            "TC3: Candidate denied GET /admin/role-audit-logs (403)",
            client.get("/api/v1/users/admin/role-audit-logs", headers=cand_headers).status_code == 403,
        )
        check(
            "TC3: Candidate denied PATCH /admin/users/{id}/role (403)",
            client.patch(f"/api/v1/users/admin/users/{user.id}/role", json={"role": "admin"}, headers=cand_headers).status_code == 403,
        )

        # ==============================================================
        # TEST CASE 4: Recruiter attempts to change another user's role
        # ==============================================================
        print("\n--- TEST CASE 4: Recruiter -> Change Another User's Role ---")
        check(
            "TC4: Recruiter denied PATCH /admin/users/{id}/role (403)",
            client.patch(f"/api/v1/users/admin/users/{user.id}/role", json={"role": "recruiter"}, headers=rec_headers).status_code == 403,
        )
        check(
            "TC4: Recruiter denied PATCH /admin/users/{id}/status with role (403)",
            client.patch(f"/api/v1/users/admin/users/{user.id}/status", json={"role": "admin"}, headers=rec_headers).status_code == 403,
        )

        # ==============================================================
        # TEST CASE 5: User attempts to modify their own role via API
        # ==============================================================
        print("\n--- TEST CASE 5: Self-Role Modification ---")
        check(
            "TC5: Candidate self-role change denied (403)",
            client.patch(f"/api/v1/users/admin/users/{cand_id}/role", json={"role": "admin"}, headers=cand_headers).status_code == 403,
        )
        check(
            "TC5: Recruiter self-role change denied (403)",
            client.patch(f"/api/v1/users/admin/users/{rec_id}/role", json={"role": "admin"}, headers=rec_headers).status_code == 403,
        )
        check(
            "TC5: Admin self-role change denied (400)",
            client.patch(f"/api/v1/users/admin/users/{admin_id}/role", json={"role": "candidate"}, headers=admin_headers).status_code == 400,
        )

        # ==============================================================
        # ADDITIONAL SECURITY: JWT Role Claim Drift Synchronization
        # ==============================================================
        print("\n--- SECURITY: JWT Claim Sync & Privilege Escalation Guard ---")
        # Craft a valid-signature token claiming role='admin' for a Candidate DB user
        drifted_token = create_access_token(subject=user.id, role="admin", email=user.email)
        drifted_headers = {"Authorization": f"Bearer {drifted_token}"}
        drift_res = client.get("/api/v1/users/admin/users", headers=drifted_headers)
        check(
            "Stale/mismatched JWT role claim rejected with 401",
            drift_res.status_code == 401,
            f"got {drift_res.status_code}: {drift_res.text}",
        )

        # Confirm Admin still has full platform access
        check(
            "Admin retains GET /admin/stats (200)",
            client.get("/api/v1/users/admin/stats", headers=admin_headers).status_code == 200,
        )
        check(
            "Admin retains GET /admin/users (200)",
            client.get("/api/v1/users/admin/users", headers=admin_headers).status_code == 200,
        )
        check(
            "Admin retains GET /admin/role-audit-logs (200)",
            client.get("/api/v1/users/admin/role-audit-logs", headers=admin_headers).status_code == 200,
        )

    finally:
        if created_ids:
            db.query(RoleChangeAuditLog).filter(RoleChangeAuditLog.affected_user_id.in_(created_ids)).delete(synchronize_session=False)
            db.query(Notification).filter(Notification.user_id.in_(created_ids)).delete(synchronize_session=False)
            db.query(UserSession).filter(UserSession.user_id.in_(created_ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(created_ids)).delete(synchronize_session=False)
            db.commit()
        db.close()

    print(f"\nSUMMARY: {len(passed)} passed, {len(failed)} failed")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
