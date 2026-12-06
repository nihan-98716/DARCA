"""
DARC-X Full Feature-by-Feature & Mitigation Verification Suite
Tests all 5 mitigation modules + core chain-of-custody features end-to-end
against the Flask backend, SQLite database, and standalone offline verifier.
"""
import io
import os
import sys
import json
import time
import hashlib
import shutil
import struct
import zlib
import zipfile
import tempfile
import subprocess
from PIL import Image
import pymupdf as fitz

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT_DIR, "Backend")
SECURITY_DIR = os.path.join(ROOT_DIR, "security")
sys.path.insert(0, BACKEND_DIR)
sys.path.insert(0, SECURITY_DIR)

# Use an isolated temporary DB & checkpoint dir by backing up or resetting cleanly
import app as backend_app
import db as backend_db
from checkpoint_engine import (
    create_checkpoint,
    verify_ledger_against_checkpoints,
    RollbackAttackError,
    HistoricalCorruptionError,
)
from crypto_engine import (
    generate_keypair,
    encrypt_private_key_with_passphrase,
    decrypt_private_key_envelope,
    create_record,
    verify_chain,
    hash_file_bytes,
)


def make_png_bytes(width=64, height=64, corrupt_crc=False, trailing=b"") -> bytes:
    img = Image.new("RGBA", (width, height), (40, 120, 200, 255))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    data = bytearray(buf.getvalue())
    if corrupt_crc:
        # Flip a byte inside the IHDR CRC (bytes 29..33)
        data[30] ^= 0xFF
    return bytes(data) + trailing


def make_pdf_bytes(incremental=False, signed=False) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "DARC-X Evidence Document")
    base = doc.tobytes()
    doc.close()
    if signed:
        base += b"\n% /ByteRange [0 100 200 300] /Type /Sig\n%%EOF\n"
    if incremental:
        base += b"\n1 0 obj\n<< /Type /Catalog >>\nendobj\nstartxref\n0\n%%EOF\n"
    return base


def make_jpeg_bytes(width=96, height=96) -> bytes:
    img = Image.new("RGB", (width, height), (110, 140, 170))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


class _AuthedClient:
    def __init__(self, raw_client):
        self._c = raw_client
        self.token = ""

    def _kw(self, kwargs):
        if self.token:
            hdrs = dict(kwargs.get("headers") or {})
            hdrs.setdefault("Authorization", f"Bearer {self.token}")
            kwargs["headers"] = hdrs
        return kwargs

    def get(self, *args, **kwargs):
        return self._c.get(*args, **self._kw(kwargs))

    def post(self, *args, **kwargs):
        return self._c.post(*args, **self._kw(kwargs))


def run_all_tests():
    raw_client = backend_app.app.test_client()
    client = _AuthedClient(raw_client)

    # Clean slate
    conn = backend_app.get_db()
    for tbl in ("audit_logs", "case_assignments", "cases", "key_rotations", "ledger_records", "files", "users"):
        conn.execute(f"DELETE FROM {tbl}")
    conn.commit()
    conn.close()
    backend_app.PRIVATE_KEYS.clear()
    backend_app.clear_checkpoints()

    # Bootstrap ADMIN for authenticated test execution
    adm = raw_client.post("/api/auth/register", json={
        "name": "Test Admin",
        "email": "testadmin@darca.local",
        "password": "TestAdminPassword!",
        "role": "ADMIN",
    }).get_json()
    client.token = adm["access_token"]
    print("[PASS] 0. System reset clean & ADMIN JWT bootstrapped")

    # ── M4: Argon2id Passphrase KDF & Key Lifecycle ─────────────────────────
    res_reg = client.post("/api/users/register", json={
        "name": "Alice (Zero-Knowledge)",
        "passphrase": "correct-horse-battery-staple",
        "algo": "ed25519",
    })
    assert res_reg.status_code == 200
    alice = res_reg.get_json()
    assert alice["kdf"] == "Argon2id"
    alice_id = alice["user_id"]
    assert alice_id not in backend_app.PRIVATE_KEYS, "Argon2id key must NOT be cached in PRIVATE_KEYS!"

    # Also register Bob (standard demo mode for multi-hop)
    bob = client.post("/api/users/register", json={"name": "Bob", "algo": "hybrid"}).get_json()
    bob_id = bob["user_id"]

    # Attempt upload WITHOUT passphrase -> must fail (401)
    jpeg_bytes = make_jpeg_bytes()
    res_no_pw = client.post("/api/files/upload", data={
        "actor_id": alice_id,
        "file": (io.BytesIO(jpeg_bytes), "evidence.jpg"),
    }, content_type="multipart/form-data")
    assert res_no_pw.status_code == 401, f"Expected 401 without passphrase, got {res_no_pw.status_code}"

    # Attempt upload WITH wrong passphrase -> must fail (401)
    res_bad_pw = client.post("/api/files/upload", data={
        "actor_id": alice_id,
        "passphrase": "wrong-passphrase",
        "file": (io.BytesIO(jpeg_bytes), "evidence.jpg"),
    }, content_type="multipart/form-data")
    assert res_bad_pw.status_code == 401, f"Expected 401 with wrong passphrase, got {res_bad_pw.status_code}"

    # Upload WITH correct passphrase -> must succeed (200)
    res_up = client.post("/api/files/upload", data={
        "actor_id": alice_id,
        "passphrase": "correct-horse-battery-staple",
        "file": (io.BytesIO(jpeg_bytes), "evidence.jpg"),
    }, content_type="multipart/form-data")
    assert res_up.status_code == 200, f"Upload failed: {res_up.data}"
    file_id = res_up.get_json()["file_id"]
    print("[PASS] M4a. Argon2id passphrase KDF enforces zero-knowledge signing")

    # Key rotation: rotate Alice's key, then verify historical signature still passes!
    res_rot = client.post(f"/api/users/{alice_id}/rotate", json={
        "old_passphrase": "correct-horse-battery-staple",
        "new_passphrase": "new-strong-passphrase-2026",
    })
    assert res_rot.status_code == 200, f"Rotation failed: {res_rot.data}"

    # Transfer to Bob, then verify chain (historical record signed by Alice's old key must still verify)
    res_tr = client.post(f"/api/files/{file_id}/action", json={
        "actor_id": bob_id,
        "action_type": "TRANSFER",
    })
    assert res_tr.status_code == 200
    res_ver = client.post(f"/api/files/{file_id}/verify")
    ver_json = res_ver.get_json()
    assert ver_json["valid"] is True and ver_json["status"] == "VERIFIED", f"Expected VERIFIED after rotation, got {ver_json}"
    assert "attribution_scope" in ver_json
    print("[PASS] M4b. Key rotation preserves historical signature verification & attribution scope")

    # Key revocation: revoke Bob, attempt action -> 403; also verify post-revocation timestamp check in verify_chain
    res_rev = client.post(f"/api/users/{bob_id}/revoke")
    assert res_rev.status_code == 200
    revoked_ts = res_rev.get_json()["revoked_at"]
    res_act_rev = client.post(f"/api/files/{file_id}/action", json={
        "actor_id": bob_id,
        "action_type": "TRANSFER",
    })
    assert res_act_rev.status_code == 403, f"Expected 403 for revoked actor, got {res_act_rev.status_code}"

    p_k, pub_k = generate_keypair()
    rec_after_rev = create_record("f-rev", hash_file_bytes(b"abc"), None, "CREATE", "u-rev", p_k)
    rec_after_rev["timestamp"] = revoked_ts + 100.0
    ver_rev = verify_chain([rec_after_rev], {"u-rev": pub_k}, hash_file_bytes(b"abc"), revoked_at_map={"u-rev": revoked_ts})
    assert ver_rev["valid"] is False and ver_rev["tamper_type"] == "KEY_REVOKED"
    print("[PASS] M4c. Key revocation blocks new signatures & flags KEY_REVOKED in verify_chain")

    # ── M2 & M3: Format-Aware Dispatcher & Calibrated Statistics ─────────────
    # 1. JPEG -> /forensics + /frequency_analysis
    res_jpeg_for = client.get(f"/api/files/{file_id}/forensics")
    assert res_jpeg_for.status_code == 200
    jf = res_jpeg_for.get_json()
    assert jf["format"] == "JPEG" and jf["dispatcher_route"] in ("JPEG_ELA_DCT_FFT", "JPEG_ELA_DCT_FFT_LSB")
    assert jf["ela_applicable"] is True
    assert "calibrated_assessment" in jf and "calibrated_tamper_probability" in jf["calibrated_assessment"]
    assert "false_positive_rate" in jf["calibrated_assessment"]["benchmark_metrics"]

    res_freq = client.post(f"/api/files/{file_id}/frequency_analysis")
    assert res_freq.status_code == 200
    assert "calibrated_assessment" in res_freq.get_json()
    print("[PASS] M3. Statistical calibration P(Tampered|x) & benchmark FPR integrated")

    # 2. PNG -> /forensics bypasses JPEG ELA; /ela rejects PNG
    png_clean = make_png_bytes()
    png_id = client.post("/api/files/upload", data={
        "actor_id": alice_id,
        "passphrase": "new-strong-passphrase-2026",
        "file": (io.BytesIO(png_clean), "clean.png"),
    }, content_type="multipart/form-data").get_json()["file_id"]

    res_png_for = client.get(f"/api/files/{png_id}/forensics")
    assert res_png_for.status_code == 200
    pf = res_png_for.get_json()
    assert pf["format"] == "PNG" and pf["jpeg_ela_bypassed"] is True and pf["crc_valid_all"] is True
    assert pf["ela_applicable"] is False

    res_png_ela = client.post(f"/api/files/{png_id}/ela")
    assert res_png_ela.status_code == 400, "ELA must refuse PNG to prevent quantization contamination"

    # Tampered PNG (corrupted CRC + trailing bytes)
    png_bad = make_png_bytes(corrupt_crc=True, trailing=b"HIDDEN_PAYLOAD")
    res_png_bad = client.post(f"/api/files/{png_id}/forensics", data={
        "file": (io.BytesIO(png_bad), "tampered.png"),
    }, content_type="multipart/form-data")
    pbf = res_png_bad.get_json()
    assert "PNG_CHUNK_CRC_MISMATCH" in pbf["tamper_indicators"]
    assert "PNG_TRAILING_DATA_AFTER_IEND" in pbf["tamper_indicators"]
    print("[PASS] M2a. PNG format-native CRC-32 & trailing-byte audit (no JPEG ELA contamination)")

    # 3. PDF -> /forensics detects incremental %%EOF and post-signature edit
    pdf_inc = make_pdf_bytes(incremental=True, signed=True)
    pdf_id = client.post("/api/files/upload", data={
        "actor_id": alice_id,
        "passphrase": "new-strong-passphrase-2026",
        "file": (io.BytesIO(pdf_inc), "contract.pdf"),
    }, content_type="multipart/form-data").get_json()["file_id"]
    res_pdf_for = client.get(f"/api/files/{pdf_id}/forensics")
    pdff = res_pdf_for.get_json()
    assert pdff["format"] == "PDF" and pdff["incremental_updates_detected"] is True
    assert pdff["post_signature_incremental_edit"] is True
    assert "PDF_POST_SIGNATURE_MODIFICATION" in pdff["tamper_indicators"]
    print("[PASS] M2b. PDF incremental xref & post-signature edit detection")

    # 4. Generic binary -> /forensics
    bin_id = client.post("/api/files/upload", data={
        "actor_id": alice_id,
        "passphrase": "new-strong-passphrase-2026",
        "file": (io.BytesIO(b"\x00\x01\x02\x03BINARY_BLOB" * 100), "firmware.bin"),
    }, content_type="multipart/form-data").get_json()["file_id"]
    res_bin_for = client.get(f"/api/files/{bin_id}/forensics")
    bf = res_bin_for.get_json()
    assert bf["dispatcher_route"] == "GENERIC_MERKLE_ENTROPY" and bf["byte_entropy_bits"] > 0
    print("[PASS] M2c. Generic binary Merkle & entropy routing")

    # ── M1: Detached Checkpoint & Rollback Detection ────────────────────────
    res_cp = client.post("/api/ledger/checkpoint", json={"request_tsa": False})
    assert res_cp.status_code == 200
    cp = res_cp.get_json()["checkpoint"]
    assert cp["epoch"] >= 1 and cp["record_count"] >= 4

    res_cps = client.get("/api/ledger/checkpoints")
    assert res_cps.status_code == 200
    assert res_cps.get_json()["consistency"]["status"] == "LEDGER_VERIFIED_CONSISTENT"

    # Rollback attack simulation in isolated temp checkpoint dir
    with tempfile.TemporaryDirectory() as tmp_cp:
        recs_full = [
            {"record_hash": hashlib.sha256(f"r{i}".encode()).hexdigest(), "timestamp": float(i)}
            for i in range(5)
        ]
        create_checkpoint(recs_full, checkpoint_dir=tmp_cp)
        # Simulate DB restored to 4 records (dropped 5th record)
        try:
            verify_ledger_against_checkpoints(recs_full[:4], checkpoint_dir=tmp_cp, raise_on_error=True)
            assert False, "Expected RollbackAttackError!"
        except RollbackAttackError:
            pass

        # Simulate historical record corruption at index 1
        recs_corrupt = [dict(r) for r in recs_full]
        recs_corrupt[1]["record_hash"] = "0" * 64
        try:
            verify_ledger_against_checkpoints(recs_corrupt, checkpoint_dir=tmp_cp, raise_on_error=True)
            assert False, "Expected HistoricalCorruptionError!"
        except HistoricalCorruptionError:
            pass
    print("[PASS] M1. Detached Epoch Checkpoints detect Rollback & Historical Corruption")

    # ── M5: Court-Admissible Forensic Dossier & Offline Verification Bundle ─
    res_dos = client.get(f"/api/files/{file_id}/dossier")
    assert res_dos.status_code == 200
    assert res_dos.data.startswith(b"%PDF-"), "Dossier must be valid PDF"
    assert b"DARC-X" in res_dos.data or len(res_dos.data) > 1000

    res_zip = client.get(f"/api/files/{file_id}/verification_bundle")
    assert res_zip.status_code == 200
    with tempfile.TemporaryDirectory() as tmp_zip:
        zpath = os.path.join(tmp_zip, "bundle.zip")
        with open(zpath, "wb") as f:
            f.write(res_zip.data)
        with zipfile.ZipFile(zpath, "r") as zf:
            names = zf.namelist()
            assert "chain.json" in names
            assert "verify_offline.py" in names
            assert "forensic_dossier.pdf" in names
            zf.extractall(tmp_zip)

        proc = subprocess.run(
            [sys.executable, os.path.join(tmp_zip, "verify_offline.py")],
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.returncode == 0, f"Offline verifier failed: {proc.stdout}\n{proc.stderr}"
        assert "[PASS]" in proc.stdout
    print("[PASS] M5. Court-Admissible PDF Dossier & Standalone verify_offline.py Bundle verified")

    # ── Core ZK Redaction & Tamper Detection Check ──────────────────────────
    charlie = client.post("/api/users/register", json={"name": "Charlie"}).get_json()
    charlie_id = charlie["user_id"]
    orig_txt = b"Line 1: Public Case Header\nLine 2: Suspect SSN 123-45-6789\nLine 3: Concluding Remarks"
    red_txt = b"Line 1: Public Case Header\n[REDACTED]\nLine 3: Concluding Remarks"
    txt_id = client.post("/api/files/upload", data={
        "actor_id": charlie_id,
        "file": (io.BytesIO(orig_txt), "report.txt"),
    }, content_type="multipart/form-data").get_json()["file_id"]

    res_red = client.post(f"/api/files/{txt_id}/redact", data={
        "actor_id": charlie_id,
        "file": (io.BytesIO(red_txt), "report_redacted.txt"),
    }, content_type="multipart/form-data")
    assert res_red.status_code == 200
    res_red_ver = client.post(f"/api/files/{txt_id}/verify")
    assert res_red_ver.get_json()["status"] == "VERIFIED_REDACTED"

    # External tamper detection
    res_tamp = client.post(f"/api/files/{txt_id}/verify", data={
        "file": (io.BytesIO(b"Line 1: Public Case Header\n[REDACTED]\nLine 3: TAMPERED Remarks"), "tampered.txt"),
    }, content_type="multipart/form-data")
    assert res_tamp.get_json()["status"] == "TAMPERED"
    print("[PASS] Core. ZK-Redaction (VERIFIED_REDACTED) & Tamper detection verified")

    # ── Security Hardening Checks (Health, Path Traversal, Reset Gate, Strict Master Key) ──
    res_health = client.get("/api/health")
    assert res_health.status_code == 200 and res_health.get_json()["status"] == "healthy"

    # Path traversal filename sanitization
    res_trav = client.post("/api/files/upload", data={
        "actor_id": charlie_id,
        "file": (io.BytesIO(b"safe payload"), "../../etc/passwd"),
    }, content_type="multipart/form-data")
    assert res_trav.status_code == 200
    trav_id = res_trav.get_json()["file_id"]
    trav_detail = client.get(f"/api/files/{trav_id}").get_json()
    assert "/" not in trav_detail["original_filename"] and ".." not in trav_detail["original_filename"]

    # Reset gate when DARCA_ENABLE_RESET=false
    os.environ["DARCA_ENABLE_RESET"] = "false"
    res_reset_blocked = client.post("/api/reset")
    assert res_reset_blocked.status_code == 403
    os.environ["DARCA_ENABLE_RESET"] = "true"

    # Strict master key check in production
    from crypto_engine import get_server_master_key
    old_mk = os.environ.pop("VERITRACE_MASTER_KEY", None)
    os.environ["DARCA_ENV"] = "production"
    try:
        get_server_master_key()
        assert False, "Expected RuntimeError when VERITRACE_MASTER_KEY is missing in production"
    except RuntimeError:
        pass
    finally:
        os.environ.pop("DARCA_ENV", None)
        if old_mk is not None:
            os.environ["VERITRACE_MASTER_KEY"] = old_mk
    print("[PASS] Hardening. /api/health, path traversal sanitization, reset gate, and strict master key verified")

    # Final clean reset so workspace DB isn't left with test artifacts
    client.post("/api/reset")
    print("\n[ALL MITIGATION & FEATURE TESTS PASSED SUCCESSFULLY]")


if __name__ == "__main__":
    run_all_tests()
