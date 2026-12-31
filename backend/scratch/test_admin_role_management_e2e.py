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
from app.core.security import hash_password


def login(client: TestClient, email: str, password: str):
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    return resp


def main():
    init_db()
    client = TestClient(app)
    db = SessionLocal()

    created_user_ids = []
    passed = []
    failed = []

    def check(name: str, condition: bool, detail: str = ""):
        if condition:
            print(f"[PASS] {name}")
            passed.append(name)
        else:
            print(f"[FAIL] {name} -- {detail}")
            failed.append((name, detail))

    try:
        # Ensure clean unique test user email
        suffix = uuid.uuid4().hex[:8]
        test_email = f"role_test_{suffix}@example.com"
        test_pwd = "TestPass123!"

        # Seeded admin, candidate, recruiter logins
        admin_login = login(client, "admin@smarthire.ai", "AdminPass123!")
        check("Admin login succeeds", admin_login.status_code == 200, admin_login.text)
        admin_token = admin_login.json()["access_token"]
        admin_id = admin_login.json()["user"]["id"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        cand_login = login(client, "candidate@smarthire.ai", "CandidatePass123!")
        check("Candidate login succeeds", cand_login.status_code == 200, cand_login.text)
        cand_headers = {"Authorization": f"Bearer {cand_login.json()['access_token']}"}

        rec_login = login(client, "recruiter@techcorp.com", "RecruiterPass123!")
        check("Recruiter login succeeds", rec_login.status_code == 200, rec_login.text)
        rec_headers = {"Authorization": f"Bearer {rec_login.json()['access_token']}"}

        # Create temporary Candidate user via DB
        temp_user = User(
            full_name=f"Rahul Test {suffix}",
            email=test_email,
            hashed_password=hash_password(test_pwd),
            role=UserRole.CANDIDATE.value,
            account_status=AccountStatus.ACTIVE.value,
        )
        db.add(temp_user)
        db.commit()
        db.refresh(temp_user)
        created_user_ids.append(temp_user.id)

        # Log in as the temporary candidate to establish an active session
        temp_login_1 = login(client, test_email, test_pwd)
        check("Temp candidate login succeeds", temp_login_1.status_code == 200, temp_login_1.text)
        temp_old_token = temp_login_1.json()["access_token"]
        temp_old_headers = {"Authorization": f"Bearer {temp_old_token}"}

        # 1. Verify /admin-dashboard HTML contains required UI elements
        page_res = client.get("/admin-dashboard")
        html = page_res.text
        check(
            "Admin dashboard HTML serves 200 with role management UI",
            page_res.status_code == 200
            and 'id="admin-user-search"' in html
            and 'id="admin-role-tabs"' in html
            and 'id="admin-admins-stat"' in html
            and 'id="admin-inactive-users"' in html
            and 'id="view-profile-modal"' in html
            and 'id="edit-role-modal"' in html
            and 'id="confirm-role-modal"' in html
            and 'id="admin-toast"' in html
            and 'id="admin-role-audit-list"' in html
            and "User ID" in html
            and "Account Status" in html
            and "Registration Date" in html,
            f"status={page_res.status_code}",
        )

        # 2. Authorization checks: unauthenticated -> 401, candidate/recruiter -> 403
        check(
            "Unauthenticated PATCH role blocked (401)",
            client.patch(f"/api/v1/users/admin/users/{temp_user.id}/role", json={"role": "recruiter"}).status_code == 401,
        )
        check(
            "Candidate PATCH role blocked (403)",
            client.patch(f"/api/v1/users/admin/users/{temp_user.id}/role", json={"role": "recruiter"}, headers=cand_headers).status_code == 403,
        )
        check(
            "Recruiter PATCH role blocked (403)",
            client.patch(f"/api/v1/users/admin/users/{temp_user.id}/role", json={"role": "recruiter"}, headers=rec_headers).status_code == 403,
        )
        check(
            "Candidate GET admin users blocked (403)",
            client.get("/api/v1/users/admin/users", headers=cand_headers).status_code == 403,
        )
        check(
            "Recruiter GET role audit logs blocked (403)",
            client.get("/api/v1/users/admin/role-audit-logs", headers=rec_headers).status_code == 403,
        )

        # 3. Search & role filtering
        search_res = client.get(f"/api/v1/users/admin/users?search=Rahul+Test+{suffix}", headers=admin_headers)
        check(
            "Admin search by name returns target user",
            search_res.status_code == 200 and any(u["id"] == temp_user.id for u in search_res.json()),
            search_res.text,
        )
        email_search_res = client.get(f"/api/v1/users/admin/users?search={test_email}", headers=admin_headers)
        check(
            "Admin search by email returns target user",
            email_search_res.status_code == 200 and len(email_search_res.json()) == 1,
            email_search_res.text,
        )
        filter_res = client.get("/api/v1/users/admin/users?role=recruiter", headers=admin_headers)
        check(
            "Admin role filter returns only recruiters",
            filter_res.status_code == 200 and all(u["role"] == "recruiter" for u in filter_res.json()),
            filter_res.text,
        )

        # 4. Security guards: invalid role, self-role change, last active admin protection
        bad_role_res = client.patch(
            f"/api/v1/users/admin/users/{temp_user.id}/role",
            json={"role": "supergod"},
            headers=admin_headers,
        )
        check("Invalid role rejected (422)", bad_role_res.status_code == 422, f"got {bad_role_res.status_code}")

        self_role_res = client.patch(
            f"/api/v1/users/admin/users/{admin_id}/role",
            json={"role": "candidate"},
            headers=admin_headers,
        )
        check("Admin self-role change rejected (400)", self_role_res.status_code == 400, f"got {self_role_res.status_code}: {self_role_res.text}")

        # Check admin stats payload structure
        stats_res = client.get("/api/v1/users/admin/stats", headers=admin_headers)
        stats_data = stats_res.json().get("data", {}) if stats_res.status_code == 200 else {}
        check(
            "Admin stats returns expected data keys",
            stats_res.status_code == 200 and all(
                k in stats_data for k in ("total_users", "candidates", "recruiters", "admins", "active_users", "inactive_users")
            ),
            stats_res.text,
        )

        # Check View Profile endpoint
        profile_res = client.get(f"/api/v1/users/admin/users/{temp_user.id}", headers=admin_headers)
        check(
            "Admin View Profile endpoint returns target user details",
            profile_res.status_code == 200 and profile_res.json()["email"] == test_email,
            profile_res.text,
        )

        # 5. Candidate -> Recruiter role transition
        promote_res = client.patch(
            f"/api/v1/users/admin/users/{temp_user.id}/role",
            json={"role": "recruiter"},
            headers=admin_headers,
        )
        check(
            "Admin promotes Candidate -> Recruiter (200)",
            promote_res.status_code == 200 and promote_res.json()["role"] == "recruiter",
            promote_res.text,
        )

        # Verify old JWT session is immediately revoked
        old_me_res = client.get("/api/v1/users/me", headers=temp_old_headers)
        check(
            "Previous JWT session revoked after role change (401)",
            old_me_res.status_code == 401,
            f"got {old_me_res.status_code}: {old_me_res.text}",
        )

        # Verify role persists on fresh login
        temp_login_2 = login(client, test_email, test_pwd)
        check(
            "Updated role (recruiter) persists after re-login",
            temp_login_2.status_code == 200 and temp_login_2.json()["user"]["role"] == "recruiter",
            temp_login_2.text,
        )
        temp_rec_headers = {"Authorization": f"Bearer {temp_login_2.json()['access_token']}"}

        # Verify audit log recorded
        audit_res = client.get("/api/v1/users/admin/role-audit-logs?limit=20", headers=admin_headers)
        matching_logs = [
            l for l in (audit_res.json() if audit_res.status_code == 200 else [])
            if l["affected_user_id"] == temp_user.id and l["previous_role"] == "candidate" and l["new_role"] == "recruiter"
        ]
        check(
            "RoleChangeAuditLog created for Candidate -> Recruiter",
            len(matching_logs) == 1 and matching_logs[0]["admin_id"] == admin_id,
            f"logs={matching_logs}",
        )

        # Verify in-app notification created
        notif_count = db.query(Notification).filter(
            Notification.user_id == temp_user.id,
            Notification.title == "Account Role Updated",
        ).count()
        check("In-app notification created for affected user", notif_count >= 1, f"count={notif_count}")

        # 6. Recruiter -> Candidate reverse role transition
        demote_res = client.patch(
            f"/api/v1/users/admin/users/{temp_user.id}/role",
            json={"role": "candidate"},
            headers=admin_headers,
        )
        check(
            "Admin changes Recruiter -> Candidate (200)",
            demote_res.status_code == 200 and demote_res.json()["role"] == "candidate",
            demote_res.text,
        )

        # Verify recruiter token revoked after reverse change
        old_rec_me = client.get("/api/v1/users/me", headers=temp_rec_headers)
        check(
            "Recruiter JWT revoked after reverse role change (401)",
            old_rec_me.status_code == 401,
            f"got {old_rec_me.status_code}",
        )

        # Verify reverse role persists on login
        temp_login_3 = login(client, test_email, test_pwd)
        check(
            "Reverse role (candidate) persists after re-login",
            temp_login_3.status_code == 200 and temp_login_3.json()["user"]["role"] == "candidate",
            temp_login_3.text,
        )

        # 7. Last active Admin protection test (using a second temporary admin if needed)
        # First confirm whether admin@smarthire.ai is the only active admin
        active_admins = db.query(User).filter(
            User.role == UserRole.ADMIN.value,
            User.account_status == AccountStatus.ACTIVE.value,
        ).all()
        if len(active_admins) >= 1:
            # Create a second admin to test that one admin cannot suspend the last active admin
            # We only test the exact single-admin guard directly via status endpoint on admin itself
            self_suspend = client.patch(
                f"/api/v1/users/admin/users/{admin_id}/status",
                json={"account_status": "suspended"},
                headers=admin_headers,
            )
            check("Admin self-suspend blocked (400)", self_suspend.status_code == 400, f"got {self_suspend.status_code}")

            if len(active_admins) == 1:
                temp_admin2 = User(
                    full_name=f"Second Admin {suffix}",
                    email=f"admin2_{suffix}@example.com",
                    hashed_password=hash_password(test_pwd),
                    role=UserRole.ADMIN.value,
                    account_status=AccountStatus.ACTIVE.value,
                )
                db.add(temp_admin2)
                db.commit()
                db.refresh(temp_admin2)
                created_user_ids.append(temp_admin2.id)

                # Promote temp_admin2 login works
                admin2_login = login(client, f"admin2_{suffix}@example.com", test_pwd)
                admin2_headers = {"Authorization": f"Bearer {admin2_login.json()['access_token']}"}
                # Demote temp_admin2 back to candidate via first admin -> succeeds because another active admin remains
                demote_a2 = client.patch(
                    f"/api/v1/users/admin/users/{temp_admin2.id}/role",
                    json={"role": "candidate"},
                    headers=admin_headers,
                )
                check(
                    "Demoting second admin succeeds while primary admin remains active",
                    demote_a2.status_code == 200 and demote_a2.json()["role"] == "candidate",
                    demote_a2.text,
                )
                # Confirm unit guard: calling _apply_secure_role_change on the sole remaining active admin fails with 400
                from app.routes.users import _apply_secure_role_change
                from fastapi import HTTPException
                fake_caller = db.query(User).filter(User.id == temp_user.id).first()
                sole_admin = db.query(User).filter(User.id == admin_id).first()
                try:
                    _apply_secure_role_change(db, fake_caller, sole_admin, "candidate")
                    check("Last active admin demotion blocked (400)", False, "No exception raised")
                except HTTPException as exc:
                    check("Last active admin demotion blocked (400)", exc.status_code == 400, f"got {exc.status_code}: {exc.detail}")
                    db.rollback()
            else:
                print(f"[INFO] {len(active_admins)} active admins present; skipping sole-admin mutation test.")

    finally:
        # Clean up temporary test users, audit logs, notifications, and sessions
        if created_user_ids:
            db.query(RoleChangeAuditLog).filter(RoleChangeAuditLog.affected_user_id.in_(created_user_ids)).delete(synchronize_session=False)
            db.query(Notification).filter(Notification.user_id.in_(created_user_ids)).delete(synchronize_session=False)
            db.query(UserSession).filter(UserSession.user_id.in_(created_user_ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(created_user_ids)).delete(synchronize_session=False)
            db.commit()
        db.close()

    print(f"\nSUMMARY: {len(passed)} passed, {len(failed)} failed")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
