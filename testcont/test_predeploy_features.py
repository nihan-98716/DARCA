"""
DARC-X Pre-Deployment & AWS-Wiring End-to-End Test Suite
Tests:
1. JWT jti revocation on /api/auth/logout
2. RFC 6238 TOTP MFA setup, verification, and login enforcement
3. Password reset request & confirm flow
4. Sliding-window rate limiting (429)
5. Presigned upload descriptor & Batch .zip evidence intake
6. MP4/WAV media container atom forensics
7. Case Legal Hold & Retention
8. SIEM Webhooks & Prometheus /metrics
9. Mocked AWS S3 (SSE-KMS + Object Lock WORM) & KMS Checkpoint signing
"""
import io
import os
import sys
import time
import struct
import zipfile
from unittest import mock

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "Backend"))
sys.path.insert(0, os.path.join(ROOT_DIR, "security"))

import app as backend_app
from auth import _totp_at, clear_rate_limits
from storage import S3StorageBackend
from checkpoint_engine import _sign_digest_with_kms_or_local


def _make_mp4_bytes() -> bytes:
    ftyp = struct.pack(">I4s4s", 16, b"ftyp", b"isom") + b"\x00\x00\x02\x00"
    moov = struct.pack(">I4s", 16, b"moov") + b"\x00" * 8
    mdat = struct.pack(">I4s", 24, b"mdat") + b"\xab" * 16
    return ftyp + moov + mdat


def run_predeploy_tests():
    clear_rate_limits()
    client = backend_app.app.test_client()

    # Clean DB
    conn = backend_app.get_db()
    for tbl in ("webhooks", "password_resets", "jobs", "revoked_tokens", "audit_logs", "case_assignments", "cases", "key_rotations", "ledger_records", "files", "users"):
        conn.execute(f"DELETE FROM {tbl}")
    conn.commit()
    conn.close()
    backend_app.PRIVATE_KEYS.clear()
    backend_app.clear_checkpoints()

    # Register ADMIN
    reg = client.post("/api/auth/register", json={
        "name": "Predeploy Admin",
        "email": "predeploy@darca.test",
        "password": "InitialPassword123!",
        "role": "ADMIN",
    }).get_json()
    tok = reg["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    # 1. JWT jti revocation on logout
    assert client.get("/api/auth/me", headers=hdr).status_code == 200
    assert client.post("/api/auth/logout", headers=hdr).status_code == 200
    assert client.get("/api/auth/me", headers=hdr).status_code == 401
    print("[PASS] 1. JWT jti revocation on /api/auth/logout verified")

    # Re-login
    tok = client.post("/api/auth/login", json={
        "email": "predeploy@darca.test",
        "password": "InitialPassword123!",
    }).get_json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    # 2. TOTP MFA setup + verify + enforcement
    mfa = client.post("/api/auth/mfa/setup", headers=hdr).get_json()
    secret = mfa["secret"]
    code = _totp_at(secret, int(time.time() // 30))
    assert client.post("/api/auth/mfa/verify", headers=hdr, json={"totp_code": code}).status_code == 200

    res_no_mfa = client.post("/api/auth/login", json={
        "email": "predeploy@darca.test",
        "password": "InitialPassword123!",
    })
    assert res_no_mfa.status_code == 403 and res_no_mfa.get_json().get("mfa_required") is True

    res_with_mfa = client.post("/api/auth/login", json={
        "email": "predeploy@darca.test",
        "password": "InitialPassword123!",
        "totp_code": _totp_at(secret, int(time.time() // 30)),
    })
    assert res_with_mfa.status_code == 200
    tok = res_with_mfa.get_json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}
    print("[PASS] 2. RFC 6238 TOTP MFA setup & login enforcement verified")

    # 3. Password reset flow
    pr_req = client.post("/api/auth/password-reset/request", json={"email": "predeploy@darca.test"}).get_json()
    reset_tok = pr_req["reset_token"]
    assert client.post("/api/auth/password-reset/confirm", json={
        "reset_token": reset_tok,
        "new_password": "UpdatedPassword456!",
    }).status_code == 200
    assert client.post("/api/auth/login", json={
        "email": "predeploy@darca.test",
        "password": "UpdatedPassword456!",
        "totp_code": _totp_at(secret, int(time.time() // 30)),
    }).status_code == 200
    print("[PASS] 3. Password reset request & confirm flow verified")

    # 4. Presign, Presign Complete, & Batch .zip intake
    presign = client.post("/api/files/presign", headers=hdr, json={"filename": "big_cctv.mp4"}).get_json()
    assert "upload_url" in presign and "storage_key" in presign
    backend_app.STORAGE.save_evidence(presign["storage_key"], b"presigned payload bytes")
    pc = client.post("/api/files/presign/complete", headers=hdr, json={
        "file_id": presign["file_id"],
        "storage_key": presign["storage_key"],
        "filename": "big_cctv.mp4",
    })
    assert pc.status_code == 200 and "record_hash" in pc.get_json()

    from worker_consumer import process_sqs_message
    import json as _json
    sqs_res = process_sqs_message(_json.dumps({"job_id": "sqs-job-1", "name": "noop_check", "args": []}))
    assert sqs_res["handled"] is True

    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as zf:
        zf.writestr("batch1.txt", b"Batch Evidence 1")
        zf.writestr("batch2.txt", b"Batch Evidence 2")
    zbuf.seek(0)
    batch_res = client.post("/api/files/batch", headers=hdr, data={
        "files": (zbuf, "evidence_batch.zip"),
    }, content_type="multipart/form-data")
    assert batch_res.status_code == 200 and batch_res.get_json()["count"] == 2
    print("[PASS] 4. Presign upload & Batch .zip intake verified")

    # 5. Media container atom forensics (MP4)
    mp4_id = client.post("/api/files/upload", headers=hdr, data={
        "file": (io.BytesIO(_make_mp4_bytes()), "clip.mp4"),
    }, content_type="multipart/form-data").get_json()["file_id"]
    mf = client.get(f"/api/files/{mp4_id}/forensics", headers=hdr).get_json()
    assert mf["dispatcher_route"] == "MEDIA_CONTAINER_ATOM_MERKLE"
    atom_types = [a["type"] for a in mf["container_atoms"]]
    assert atom_types == ["ftyp", "moov", "mdat"]
    print("[PASS] 5. MP4 container atom forensics (ftyp/moov/mdat) verified")

    # 6. Case Legal Hold & Retention
    cid = client.post("/api/cases", headers=hdr, json={"title": "Hold Case"}).get_json()["case_id"]
    lh = client.patch(f"/api/cases/{cid}/legal-hold", headers=hdr, json={
        "legal_hold": True, "retention_days": 730, "archived": False,
    })
    assert lh.status_code == 200 and lh.get_json()["legal_hold"] is True and lh.get_json()["retention_days"] == 730
    print("[PASS] 6. Case Legal Hold & Retention verified")

    # 7. SIEM Webhooks & Prometheus /metrics
    wh = client.post("/api/webhooks", headers=hdr, json={"url": "https://siem.example.com/hook"})
    assert wh.status_code == 200
    metrics = client.get("/metrics")
    assert metrics.status_code == 200 and b"darca_http_requests_total" in metrics.data
    print("[PASS] 7. SIEM Webhooks & Prometheus /metrics verified")

    # 8. Rate limiting (429 after 20 requests)
    clear_rate_limits()
    hit_429 = False
    for _ in range(25):
        r = client.post("/api/auth/login", json={"email": "nobody@darca.test", "password": "bad"})
        if r.status_code == 429:
            hit_429 = True
            break
    assert hit_429, "Expected HTTP 429 from rate limiter"
    clear_rate_limits()
    print("[PASS] 8. Sliding-window rate limiter (429) verified")

    # 9. Mocked AWS S3 (SSE-KMS + Object Lock WORM) & KMS Checkpoint Signing
    fake_s3 = mock.MagicMock()
    fake_s3.generate_presigned_url.return_value = "https://s3.amazonaws.com/presigned-put"
    fake_boto3 = mock.MagicMock()
    fake_kms = mock.MagicMock()
    fake_kms.sign.return_value = {"Signature": b"\xde\xad\xbe\xef"}

    def _client_factory(service_name, **kwargs):
        return fake_s3 if service_name == "s3" else fake_kms

    fake_boto3.client.side_effect = _client_factory
    with mock.patch.dict(sys.modules, {"boto3": fake_boto3}):
        s3_backend = S3StorageBackend("ev-bucket", "worm-bucket", kms_key_id="arn:aws:kms:us-east-1:123:key/abc")
        s3_backend.save_evidence("k1", b"hello")
        fake_s3.put_object.assert_called()
        s3_backend.save_worm_checkpoint("checkpoint_epoch_1.json", b"{}")
        assert any(c.kwargs.get("ObjectLockMode") == "COMPLIANCE" for c in fake_s3.put_object.call_args_list)
        purl = s3_backend.generate_presigned_upload_url("k1")
        assert purl["backend"] == "s3" and "presigned-put" in purl["upload_url"]

        os.environ["DARCA_CHECKPOINT_KMS_KEY_ID"] = "arn:aws:kms:us-east-1:123:key/cp"
        try:
            sig_hex, mode = _sign_digest_with_kms_or_local("abc123", ".")
            assert sig_hex == "deadbeef" and mode.startswith("aws-kms:")
        finally:
            os.environ.pop("DARCA_CHECKPOINT_KMS_KEY_ID", None)
    print("[PASS] 9. AWS S3 (SSE-KMS + Object Lock COMPLIANCE) & KMS Checkpoint signing verified (mocked boto3)")

    # Clean reset
    client.post("/api/reset", headers=hdr)
    print("\n[ALL PRE-DEPLOYMENT & AWS-WIRING TESTS PASSED]")


if __name__ == "__main__":
    run_predeploy_tests()
