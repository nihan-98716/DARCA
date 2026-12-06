"""
DARC-X Full RBAC & Multi-Tenant Authorization Test Suite
Verifies:
- 401 on unauthenticated access
- Bootstrap ADMIN registration & privilege escalation prevention (403)
- Role matrix across ADMIN, EXAMINER, CUSTODIAN, AUDITOR, VIEWER
- Object-level case assignment isolation for CUSTODIAN
- Audit log recording of both allowed and forbidden actions
"""
import io
import os
import sys

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "Backend"))
sys.path.insert(0, os.path.join(ROOT_DIR, "security"))

import app as backend_app


def _auth_hdr(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def run_rbac_tests():
    client = backend_app.app.test_client()

    # Clean start
    r_reset = client.post("/api/reset")
    assert r_reset.status_code in (200, 403)
    if r_reset.status_code == 403:
        # If an admin already exists from prior run, login or clear DB directly for test isolation
        conn = backend_app.get_db()
        for tbl in ("audit_logs", "case_assignments", "cases", "key_rotations", "ledger_records", "files", "users"):
            conn.execute(f"DELETE FROM {tbl}")
        conn.commit()
        conn.close()
        backend_app.PRIVATE_KEYS.clear()
        backend_app.clear_checkpoints()

    # 1. Unauthenticated access -> 401
    assert client.get("/api/files").status_code == 401
    assert client.get("/api/users").status_code == 401
    assert client.post("/api/ledger/checkpoint").status_code == 401
    print("[PASS] RBAC-1: Unauthenticated requests rejected with 401")

    # 2. Bootstrap ADMIN
    adm = client.post("/api/auth/register", json={
        "name": "Admin User",
        "email": "admin@darca.test",
        "password": "AdminPassword123!",
        "role": "ADMIN",
    }).get_json()
    adm_tok = adm["access_token"]

    # 3. Non-ADMIN cannot self-register as ADMIN/EXAMINER/AUDITOR (403)
    res_esc = client.post("/api/auth/register", json={
        "name": "Attacker",
        "email": "attacker@darca.test",
        "password": "pw",
        "role": "ADMIN",
    })
    assert res_esc.status_code == 403
    print("[PASS] RBAC-2: Privilege escalation on /api/auth/register blocked with 403")

    # 4. Provision EXAMINER, CUSTODIAN_1, CUSTODIAN_2, AUDITOR, VIEWER
    def provision(name, email, role):
        r = client.post("/api/users/register", headers=_auth_hdr(adm_tok), json={
            "name": name, "email": email, "password": "Password123!", "role": role,
        })
        assert r.status_code == 200, r.data
        login = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
        assert login.status_code == 200
        return login.get_json()

    examiner = provision("Examiner One", "examiner@darca.test", "EXAMINER")
    cust1 = provision("Custodian One", "cust1@darca.test", "CUSTODIAN")
    cust2 = provision("Custodian Two", "cust2@darca.test", "CUSTODIAN")
    auditor = provision("Auditor One", "auditor@darca.test", "AUDITOR")
    viewer = provision("Viewer One", "viewer@darca.test", "VIEWER")

    ex_tok = examiner["access_token"]
    c1_tok = cust1["access_token"]
    c2_tok = cust2["access_token"]
    aud_tok = auditor["access_token"]
    view_tok = viewer["access_token"]
    print("[PASS] RBAC-3: All 5 roles provisioned and authenticated via JWT")

    # 5. Cases & Object-level isolation
    case_a = client.post("/api/cases", headers=_auth_hdr(ex_tok), json={"title": "Case A"}).get_json()["case_id"]
    case_b = client.post("/api/cases", headers=_auth_hdr(ex_tok), json={"title": "Case B"}).get_json()["case_id"]

    # Assign cust1 ONLY to Case A
    assert client.post(f"/api/cases/{case_a}/assign", headers=_auth_hdr(ex_tok), json={
        "user_id": cust1["user"]["id"],
    }).status_code == 200

    # Examiner uploads evidence to Case A and Case B
    file_a = client.post("/api/files/upload", headers=_auth_hdr(ex_tok), data={
        "case_id": case_a,
        "file": (io.BytesIO(b"evidence A"), "a.txt"),
    }, content_type="multipart/form-data").get_json()["file_id"]

    file_b = client.post("/api/files/upload", headers=_auth_hdr(ex_tok), data={
        "case_id": case_b,
        "file": (io.BytesIO(b"evidence B"), "b.txt"),
    }, content_type="multipart/form-data").get_json()["file_id"]

    # Custodian 1 can access Case A, blocked (403) from Case B
    assert client.get(f"/api/files/{file_a}", headers=_auth_hdr(c1_tok)).status_code == 200
    assert client.get(f"/api/files/{file_b}", headers=_auth_hdr(c1_tok)).status_code == 403
    assert client.post(f"/api/files/{file_b}/action", headers=_auth_hdr(c1_tok), json={
        "action_type": "TRANSFER",
    }).status_code == 403
    # Custodian 2 (unassigned) sees neither in list
    c2_files = client.get("/api/files", headers=_auth_hdr(c2_tok)).get_json()
    assert len(c2_files) == 0
    print("[PASS] RBAC-4: Object-level case assignment isolation enforced for CUSTODIAN")

    # 6. VIEWER & AUDITOR permissions
    assert client.post(f"/api/files/{file_a}/verify", headers=_auth_hdr(view_tok)).status_code == 200
    assert client.get("/api/ledger/checkpoints", headers=_auth_hdr(view_tok)).status_code == 200
    assert client.post("/api/files/upload", headers=_auth_hdr(view_tok), data={
        "file": (io.BytesIO(b"x"), "x.txt"),
    }, content_type="multipart/form-data").status_code == 403
    assert client.get(f"/api/files/{file_a}/forensics", headers=_auth_hdr(view_tok)).status_code == 403
    assert client.get(f"/api/files/{file_a}/dossier", headers=_auth_hdr(view_tok)).status_code == 403
    assert client.get("/api/audit-logs", headers=_auth_hdr(view_tok)).status_code == 403

    assert client.get(f"/api/files/{file_a}/forensics", headers=_auth_hdr(aud_tok)).status_code == 200
    assert client.get(f"/api/files/{file_a}/dossier", headers=_auth_hdr(aud_tok)).status_code == 200
    assert client.post("/api/ledger/checkpoint", headers=_auth_hdr(aud_tok), json={}).status_code == 200
    assert client.get("/api/audit-logs", headers=_auth_hdr(aud_tok)).status_code == 200
    assert client.post("/api/files/upload", headers=_auth_hdr(aud_tok), data={
        "file": (io.BytesIO(b"x"), "x.txt"),
    }, content_type="multipart/form-data").status_code == 403
    print("[PASS] RBAC-5: VIEWER and AUDITOR role boundaries enforced")

    # 7. Audit logs captured events
    logs = client.get("/api/audit-logs?limit=50", headers=_auth_hdr(adm_tok)).get_json()
    actions = {l["action"] for l in logs}
    assert "USER_LOGIN" in actions
    assert "CASE_CREATED" in actions
    assert "RBAC_FORBIDDEN" in actions
    assert "FILE_ACCESS_DENIED" in actions
    assert "CHECKPOINT_CREATED" in actions
    print("[PASS] RBAC-6: Security audit_logs captured all allowed & denied events")

    # Clean reset as ADMIN
    assert client.post("/api/reset", headers=_auth_hdr(adm_tok)).status_code == 200
    print("\n[ALL RBAC & MULTI-TENANT AUTHORIZATION TESTS PASSED]")


if __name__ == "__main__":
    run_rbac_tests()
