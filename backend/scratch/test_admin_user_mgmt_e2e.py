"""End-to-end test suite for the upgraded Admin User Management module."""
import os
import sys
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal, init_db
from app.models.admin_audit import AdminActionAuditLog, PasswordResetToken
from app.models.role_audit import RoleChangeAuditLog
from app.models.session import UserSession
from app.models.user import User

init_db()
client = TestClient(app)

passed = 0
failed = 0


def check(name: str, condition: bool, detail: str = ""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  [PASS] {name}")
    else:
        failed += 1
        print(f"  [FAIL] {name} — {detail}")


def login(email: str, password: str):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def main():
    db = SessionLocal()
    created_user_id = None

    try:
        print("=== Upgraded Admin User Management E2E Tests ===")

        # 1. HTML pages
        r_dash = client.get("/admin-dashboard")
        check("/admin-dashboard returns 200", r_dash.status_code == 200)
        check("Dashboard has Create User button", 'id="admin-create-user-open-btn"' in r_dash.text)
        check("Dashboard has Last Login column", "Last Login" in r_dash.text)
        check("Dashboard has Create User modal", 'id="create-user-modal"' in r_dash.text)
        check("Dashboard links to /admin-user-detail", "/admin-user-detail" in r_dash.text)

        r_det = client.get("/admin-user-detail")
        check("/admin-user-detail returns 200", r_det.status_code == 200)
        check("Detail page has edit form", 'id="aud-edit-form"' in r_det.text)
        check("Detail page has activity timeline", 'id="aud-timeline"' in r_det.text)
        check("Detail page has password reset button", 'id="aud-reset-pw-btn"' in r_det.text)

        # 2. Auth
        admin_tok = login("admin@smarthire.ai", "AdminPass123!").json()["access_token"]
        cand_tok = login("candidate@smarthire.ai", "CandidatePass123!").json()["access_token"]
        adm_h = {"Authorization": f"Bearer {admin_tok}"}
        cand_h = {"Authorization": f"Bearer {cand_tok}"}

        # 3. RBAC: Candidate blocked from new admin endpoints
        check("Candidate blocked (403) from POST /admin/users", client.post(
            "/api/v1/users/admin/users",
            json={
                "full_name": "Evil",
                "email": f"evil_{uuid.uuid4().hex[:6]}@x.com",
                "role": "admin",
                "password": "StrongPassword1!",
                "confirm_password": "StrongPassword1!",
            },
            headers=cand_h,
        ).status_code == 403)
        check("Candidate blocked (403) from GET /admin/audit-logs",
              client.get("/api/v1/users/admin/audit-logs", headers=cand_h).status_code == 403)

        # 4. Create user (no plaintext password in response)
        new_email = f"adm_e2e_{uuid.uuid4().hex[:8]}@example.com"
        init_pw = "TempStrong1!"
        r_create = client.post(
            "/api/v1/users/admin/users",
            json={
                "full_name": "Admin E2E User",
                "email": new_email,
                "phone_number": "+919876543210",
                "role": "candidate",
                "account_status": "active",
                "password": init_pw,
                "confirm_password": init_pw,
            },
            headers=adm_h,
        )
        check("Admin creates new user (201)", r_create.status_code == 201, r_create.text)
        check("Response never contains plaintext password", init_pw not in r_create.text)
        check("Response never contains hashed_password", "hashed_password" not in r_create.text)
        created_user_id = r_create.json()["user"]["id"]

        # 5. Search by name, email, and role + filter
        r_s_name = client.get("/api/v1/users/admin/users?search=Admin%20E2E%20User", headers=adm_h)
        check("Search by name finds created user", any(u["id"] == created_user_id for u in r_s_name.json()))

        r_s_email = client.get(f"/api/v1/users/admin/users?search={new_email}", headers=adm_h)
        check("Search by email finds created user", any(u["id"] == created_user_id for u in r_s_email.json()))

        r_s_role = client.get("/api/v1/users/admin/users?search=recruiter", headers=adm_h)
        check("Search by role returns recruiters", r_s_role.status_code == 200 and len(r_s_role.json()) >= 1)

        r_f_rec = client.get("/api/v1/users/admin/users?role=recruiter", headers=adm_h)
        check("Filter by role=recruiter returns only recruiters", all(u["role"] == "recruiter" for u in r_f_rec.json()))

        # 6. Edit profile details (cannot silently escalate role)
        r_edit = client.put(
            f"/api/v1/users/admin/users/{created_user_id}",
            json={
                "full_name": "Updated E2E User",
                "headline": "Backend Developer",
                "role": "admin",  # ignored by schema
            },
            headers=adm_h,
        )
        check("Edit profile returns 200", r_edit.status_code == 200, r_edit.text)
        check("Name updated", r_edit.json()["full_name"] == "Updated E2E User")
        check("Role unchanged via profile edit (prevents escalation)", r_edit.json()["role"] == "candidate")

        # 7. Role change + self-change guard
        r_role = client.patch(
            f"/api/v1/users/admin/users/{created_user_id}/role",
            json={"role": "recruiter"},
            headers=adm_h,
        )
        check("Role changed to recruiter (200)", r_role.status_code == 200 and r_role.json()["role"] == "recruiter")

        admin_me = client.get("/api/v1/users/me", headers=adm_h).json()
        r_self_demote = client.patch(
            f"/api/v1/users/admin/users/{admin_me['id']}/role",
            json={"role": "candidate"},
            headers=adm_h,
        )
        check("Admin cannot demote self (400)", r_self_demote.status_code == 400)

        # 8. Login as created user to populate last_login_at
        r_ulogin = login(new_email, init_pw)
        check("Created user logs in", r_ulogin.status_code == 200)

        # 9. Check activity endpoint & last_login_at
        r_act = client.get(f"/api/v1/users/admin/users/{created_user_id}/activity", headers=adm_h)
        check("GET /activity returns 200", r_act.status_code == 200, r_act.text)
        act = r_act.json()
        check("last_login_at populated after login", act["user"]["last_login_at"] is not None)
        check("activity_timeline includes login & admin actions", len(act["activity_timeline"]) >= 3)

        # 10. Deactivate account blocks login
        r_deact = client.patch(
            f"/api/v1/users/admin/users/{created_user_id}/status",
            json={"account_status": "inactive"},
            headers=adm_h,
        )
        check("Deactivate succeeds (200)", r_deact.status_code == 200 and r_deact.json()["account_status"] == "inactive")
        check("Inactive user cannot log in (403)", login(new_email, init_pw).status_code == 403)

        # Reactivate
        r_react = client.patch(
            f"/api/v1/users/admin/users/{created_user_id}/status",
            json={"account_status": "active"},
            headers=adm_h,
        )
        check("Reactivate succeeds (200)", r_react.status_code == 200)

        # 11. Secure password reset workflow
        r_rst_init = client.post(f"/api/v1/users/admin/users/{created_user_id}/password-reset", headers=adm_h)
        check("Password reset initiated (200)", r_rst_init.status_code == 200, r_rst_init.text)
        reset_tok = r_rst_init.json()["reset_token"]
        check("Reset token stored hashed (not plaintext)", db.query(PasswordResetToken).filter(
            PasswordResetToken.token_hash == reset_tok
        ).first() is None)

        new_pw = "NewResetPass2!"
        r_rst_done = client.post(
            f"/api/v1/users/admin/users/{created_user_id}/complete-password-reset",
            json={"token": reset_tok, "new_password": new_pw, "confirm_password": new_pw},
            headers=adm_h,
        )
        check("Password reset completed (200)", r_rst_done.status_code == 200, r_rst_done.text)
        check("Reusing reset token rejected (400)", client.post(
            f"/api/v1/users/admin/users/{created_user_id}/complete-password-reset",
            json={"token": reset_tok, "new_password": "AnotherPass3!", "confirm_password": "AnotherPass3!"},
            headers=adm_h,
        ).status_code == 400)
        check("Old password no longer works (401)", login(new_email, init_pw).status_code == 401)
        check("New password works (200)", login(new_email, new_pw).status_code == 200)

        # 12. Unified audit log contains actions
        r_logs = client.get("/api/v1/users/admin/audit-logs?limit=50", headers=adm_h)
        check("GET /admin/audit-logs returns 200", r_logs.status_code == 200)
        actions = {l["action"] for l in r_logs.json() if l["target_user_id"] == created_user_id}
        for exp_act in ["user_created", "profile_updated", "role_changed", "status_changed", "password_reset_initiated", "password_reset_completed"]:
            check(f"Audit log records '{exp_act}'", exp_act in actions, f"found: {actions}")

    finally:
        try:
            if created_user_id:
                db.query(PasswordResetToken).filter(PasswordResetToken.user_id == created_user_id).delete(synchronize_session=False)
                db.query(AdminActionAuditLog).filter(AdminActionAuditLog.target_user_id == created_user_id).delete(synchronize_session=False)
                db.query(RoleChangeAuditLog).filter(RoleChangeAuditLog.affected_user_id == created_user_id).delete(synchronize_session=False)
                db.query(UserSession).filter(UserSession.user_id == created_user_id).delete(synchronize_session=False)
                db.query(User).filter(User.id == created_user_id).delete(synchronize_session=False)
                db.commit()
        except Exception as e:
            db.rollback()
            print(f"[WARN] Cleanup error: {e}")
        db.close()

    print(f"\nSUMMARY: {passed} passed, {failed} failed")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
