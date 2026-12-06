from flask import Flask, request, jsonify, send_file, g
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os, uuid, json, time, io, copy
import sys
from typing import Optional

# Load environment variables from .env file at project root (before all other imports)
from dotenv import load_dotenv
_ENV_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env"))
load_dotenv(dotenv_path=_ENV_PATH, override=False)


SECURITY_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "security"))
if SECURITY_DIR not in sys.path:
    sys.path.insert(0, SECURITY_DIR)

from db import get_db, init_db, verify_ledger_consistency, log_audit_event, DEFAULT_ORG_ID, VALID_ROLES
from auth import (
    hash_password, verify_password, issue_tokens, decode_jwt,
    get_current_user, require_auth, require_role, check_file_access,
    rate_limit, revoke_token, generate_totp_secret, verify_totp, build_otpauth_uri,
)
from storage import get_storage_backend
from worker import submit_job, get_job_status, async_notarize_record
from crypto_engine import (
    generate_keypair, pubkey_to_str, pubkey_from_str,
    privkey_to_str, privkey_from_str,
    encrypt_private_key_envelope, encrypt_private_key_with_passphrase,
    decrypt_private_key_envelope,
    hash_file_bytes, create_record, verify_chain,
    validate_editorial_manifest
)
from ela import compute_ela, compute_lsb_steganography
from checkpoint_engine import create_checkpoint, list_checkpoints, clear_checkpoints, DEFAULT_CHECKPOINT_DIR
from forensics_dispatcher import detect_format, dispatch_forensic_analysis
from forensic_dossier import generate_forensic_dossier_pdf, generate_verification_bundle_zip

app = Flask(__name__)
_cors_origins = os.environ.get("DARCA_CORS_ORIGINS", "*").strip()
CORS(app, resources={r"/api/*": {"origins": [o.strip() for o in _cors_origins.split(",")] if _cors_origins != "*" else "*"}})
app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("DARCA_MAX_UPLOAD_MB", "50")) * 1024 * 1024
init_db()
verify_ledger_consistency(raise_on_error=True)

def safe_pubkey_from_str(pub_str):
    if not pub_str:
        return None
    try:
        return pubkey_from_str(pub_str)
    except Exception:
        return None

UPLOAD_DIR = os.environ.get("DARCA_UPLOAD_DIR") or os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
STORAGE = get_storage_backend(UPLOAD_DIR, DEFAULT_CHECKPOINT_DIR)

_METRICS = {"requests_total": 0, "errors_4xx_5xx": 0, "tamper_detected": 0}


@app.before_request
def _start_request_timer():
    g._req_start = time.time()
    g._request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())


@app.after_request
def _structured_request_log(response):
    _METRICS["requests_total"] += 1
    if response.status_code >= 400:
        _METRICS["errors_4xx_5xx"] += 1
    if os.environ.get("DARCA_JSON_LOGS", "false").lower() == "true":
        u = getattr(g, "current_user", None) or {}
        latency_ms = round((time.time() - getattr(g, "_req_start", time.time())) * 1000, 2)
        print(json.dumps({
            "request_id": getattr(g, "_request_id", None),
            "method": request.method,
            "path": request.path,
            "status": response.status_code,
            "latency_ms": latency_ms,
            "user_id": u.get("id"),
            "org_id": u.get("org_id"),
        }))
    response.headers["X-Request-ID"] = getattr(g, "_request_id", "")
    return response


def _dispatch_webhook(event_type: str, payload: dict, org_id: str = DEFAULT_ORG_ID):
    """Dispatches SIEM/webhook notifications asynchronously for critical security events."""
    try:
        conn = get_db()
        rows = conn.execute("SELECT url, events FROM webhooks WHERE org_id=?", (org_id,)).fetchall()
        conn.close()
        for r in rows:
            events = json.loads(r["events"]) if isinstance(r["events"], str) else []
            if "*" in events or event_type in events:
                import urllib.request
                def _post(url=r["url"]):
                    req = urllib.request.Request(
                        url,
                        data=json.dumps({"event": event_type, "timestamp": time.time(), "payload": payload}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                    )
                    urllib.request.urlopen(req, timeout=3.0)
                submit_job(f"webhook:{event_type}", _post, get_db)
    except Exception:
        pass


def _safe_filename(name: str, fallback: str = "evidence.bin") -> str:
    cleaned = secure_filename(name or "")
    return cleaned or fallback

# Demo keys cached in memory and persisted in SQLite db so restarts/reloads never lose credentials
PRIVATE_KEYS = {}


def _get_private_key(actor_id: str, passphrase: str = None):
    """Retrieve private key from memory cache, SQLite db (Argon2id or AES-256-GCM envelope), or recover for demo custodian."""
    if not actor_id:
        return None

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (actor_id,)).fetchone()
    if not user:
        conn.close()
        return None

    if user["revoked_at"] is not None:
        conn.close()
        raise PermissionError(f"Custodian key for '{actor_id}' has been revoked")

    # Load from SQLite if saved (decrypt Argon2id v2 or AES-256-GCM v1 envelope)
    if "private_key" in user.keys() and user["private_key"]:
        raw_env = user["private_key"]
        is_argon2 = False
        try:
            env_json = json.loads(raw_env)
            is_argon2 = isinstance(env_json, dict) and (env_json.get("v") == 2 or env_json.get("kdf") == "Argon2id")
        except Exception:
            pass

        if is_argon2:
            conn.close()
            # Zero-Knowledge: never cache Argon2id-protected private keys in PRIVATE_KEYS
            return decrypt_private_key_envelope(raw_env, actor_id, passphrase=passphrase)

        if actor_id in PRIVATE_KEYS:
            conn.close()
            return PRIVATE_KEYS[actor_id]

        try:
            priv = decrypt_private_key_envelope(raw_env, actor_id)
            if priv:
                PRIVATE_KEYS[actor_id] = priv
                # Auto-upgrade legacy plaintext keys in DB to encrypted envelope format
                if not raw_env.startswith('{"v":'):
                    try:
                        enc_env = encrypt_private_key_envelope(priv, actor_id)
                        conn.execute("UPDATE users SET private_key=? WHERE id=?", (enc_env, actor_id))
                        conn.commit()
                    except Exception:
                        pass
                conn.close()
                return priv
        except Exception as e:
            conn.close()
            raise ValueError(f"Failed to decrypt private key for '{actor_id}': {e}")

    if actor_id in PRIVATE_KEYS:
        conn.close()
        return PRIVATE_KEYS[actor_id]

    # If the user existed in SQLite before private keys were persisted,
    # generate a valid keypair and update the database so they can sign immediately!
    priv, pub = generate_keypair()
    PRIVATE_KEYS[actor_id] = priv
    enc_envelope = encrypt_private_key_envelope(priv, actor_id)
    try:
        conn.execute(
            "UPDATE users SET private_key=?, public_key=? WHERE id=?",
            (enc_envelope, pubkey_to_str(pub), actor_id)
        )
        conn.commit()
    except Exception:
        pass
    conn.close()
    return priv


@app.route("/api/auth/register", methods=["POST"])
@rate_limit(max_requests=20, window_sec=60)
def auth_register():
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""
    requested_role = (body.get("role") or "CUSTODIAN").upper()
    passphrase = body.get("passphrase")
    algo = body.get("algo", "ed25519")

    if not name or not email or not password:
        return jsonify({"error": "name, email, and password are required"}), 400
    if requested_role not in VALID_ROLES:
        return jsonify({"error": f"Invalid role. Must be one of {VALID_ROLES}"}), 400

    conn = get_db()
    admin_count = conn.execute("SELECT COUNT(*) as cnt FROM users WHERE role='ADMIN' AND password_hash IS NOT NULL").fetchone()["cnt"]
    existing = conn.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
    if existing:
        conn.close()
        return jsonify({"error": "Email already registered"}), 409

    # Bootstrap: first password-authenticated user can register as ADMIN; afterwards privileged roles require ADMIN JWT
    if admin_count > 0 and requested_role in ("ADMIN", "EXAMINER", "AUDITOR"):
        try:
            caller = get_current_user()
        except Exception:
            caller = None
        if not caller or caller.get("role") != "ADMIN":
            conn.close()
            return jsonify({"error": f"Only ADMIN can provision role '{requested_role}'"}), 403
    conn.close()

    user_id = str(uuid.uuid4())
    priv, pub = generate_keypair(algo=algo)
    if passphrase:
        enc_envelope = encrypt_private_key_with_passphrase(priv, user_id, passphrase)
        kdf_mode = "Argon2id"
    else:
        PRIVATE_KEYS[user_id] = priv
        enc_envelope = encrypt_private_key_envelope(priv, user_id)
        kdf_mode = "server_master_key"

    pw_hash = hash_password(password)
    now_ts = time.time()
    conn = get_db()
    conn.execute(
        """INSERT INTO users (id, name, email, password_hash, role, org_id, public_key, private_key, revoked_at, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)""",
        (user_id, name, email, pw_hash, requested_role, DEFAULT_ORG_ID, pubkey_to_str(pub), enc_envelope, now_ts),
    )
    conn.commit()
    user_row = dict(conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone())
    conn.close()

    tokens = issue_tokens(user_row)
    log_audit_event(
        "USER_REGISTER", status="SUCCESS", user_id=user_id, user_email=email,
        role=requested_role, resource_type="user", resource_id=user_id,
        details=f"kdf={kdf_mode}, algo={algo}", ip_address=request.remote_addr,
    )
    return jsonify({
        **tokens,
        "user": {
            "id": user_id, "user_id": user_id, "name": name, "email": email,
            "role": requested_role, "org_id": DEFAULT_ORG_ID,
            "public_key": pubkey_to_str(pub), "kdf": kdf_mode, "algo": algo,
        },
    })


@app.route("/api/auth/login", methods=["POST"])
@rate_limit(max_requests=20, window_sec=60)
def auth_login():
    body = request.get_json(silent=True) or {}
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""
    totp_code = body.get("totp_code") or ""
    if not email or not password:
        return jsonify({"error": "email and password are required"}), 400

    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    conn.close()
    if not row or not verify_password(password, row["password_hash"]):
        log_audit_event("USER_LOGIN", status="FAILED", user_email=email, details="Invalid credentials", ip_address=request.remote_addr)
        return jsonify({"error": "Invalid email or password"}), 401

    user = dict(row)
    if user.get("revoked_at") is not None:
        log_audit_event("USER_LOGIN", status="DENIED", user_id=user["id"], user_email=email, role=user["role"], details="Account revoked", ip_address=request.remote_addr)
        return jsonify({"error": "Account has been revoked"}), 403

    if user.get("mfa_enabled"):
        if not totp_code:
            return jsonify({"error": "MFA TOTP code required", "mfa_required": True}), 403
        if not verify_totp(user.get("mfa_secret") or "", totp_code):
            log_audit_event("MFA_FAILED", status="DENIED", user_id=user["id"], user_email=email, role=user["role"], ip_address=request.remote_addr)
            return jsonify({"error": "Invalid MFA TOTP code", "mfa_required": True}), 401

    tokens = issue_tokens(user)
    log_audit_event("USER_LOGIN", status="SUCCESS", user_id=user["id"], user_email=email, role=user["role"], ip_address=request.remote_addr)
    return jsonify({
        **tokens,
        "user": {
            "id": user["id"], "user_id": user["id"], "name": user["name"], "email": user["email"],
            "role": user["role"], "org_id": user["org_id"], "public_key": user["public_key"],
            "mfa_enabled": bool(user.get("mfa_enabled")),
        },
    })


@app.route("/api/auth/logout", methods=["POST"])
@require_auth
def auth_logout():
    u = g.current_user
    revoke_token(u.get("_token_jti"), u["id"], u.get("_token_exp"))
    log_audit_event("USER_LOGOUT", status="SUCCESS", user_id=u["id"], user_email=u.get("email"), role=u["role"], ip_address=request.remote_addr)
    return jsonify({"success": True, "message": "Session token revoked"})


@app.route("/api/auth/mfa/setup", methods=["POST"])
@require_auth
def auth_mfa_setup():
    u = g.current_user
    secret = generate_totp_secret()
    conn = get_db()
    conn.execute("UPDATE users SET mfa_secret=? WHERE id=?", (secret, u["id"]))
    conn.commit()
    conn.close()
    uri = build_otpauth_uri(u.get("email") or u["id"], secret)
    return jsonify({"secret": secret, "otpauth_uri": uri})


@app.route("/api/auth/mfa/verify", methods=["POST"])
@require_auth
def auth_mfa_verify():
    u = g.current_user
    body = request.get_json(silent=True) or {}
    code = body.get("totp_code") or ""
    if not verify_totp(u.get("mfa_secret") or "", code):
        return jsonify({"error": "Invalid TOTP code"}), 400
    conn = get_db()
    conn.execute("UPDATE users SET mfa_enabled=1 WHERE id=?", (u["id"],))
    conn.commit()
    conn.close()
    log_audit_event("MFA_ENABLED", status="SUCCESS", user_id=u["id"], user_email=u.get("email"), role=u["role"], ip_address=request.remote_addr)
    return jsonify({"success": True, "mfa_enabled": True})


@app.route("/api/auth/password-reset/request", methods=["POST"])
@rate_limit(max_requests=10, window_sec=60)
def password_reset_request():
    body = request.get_json(silent=True) or {}
    email = (body.get("email") or "").strip().lower()
    if not email:
        return jsonify({"error": "email is required"}), 400
    conn = get_db()
    user = conn.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
    reset_token = None
    if user:
        reset_token = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO password_resets (token, user_id, expires_at, used) VALUES (?, ?, ?, 0)",
            (reset_token, user["id"], time.time() + 900),
        )
        conn.commit()
    conn.close()
    resp = {"success": True, "message": "If account exists, password reset token generated."}
    if os.environ.get("DARCA_ENV") != "production" and reset_token:
        resp["reset_token"] = reset_token
    return jsonify(resp)


@app.route("/api/auth/password-reset/confirm", methods=["POST"])
@rate_limit(max_requests=10, window_sec=60)
def password_reset_confirm():
    body = request.get_json(silent=True) or {}
    token = body.get("reset_token") or ""
    new_password = body.get("new_password") or ""
    if not token or not new_password:
        return jsonify({"error": "reset_token and new_password are required"}), 400
    conn = get_db()
    row = conn.execute("SELECT * FROM password_resets WHERE token=?", (token,)).fetchone()
    if not row or row["used"] or row["expires_at"] < time.time():
        conn.close()
        return jsonify({"error": "Invalid or expired reset token"}), 400
    conn.execute("UPDATE users SET password_hash=? WHERE id=?", (hash_password(new_password), row["user_id"]))
    conn.execute("UPDATE password_resets SET used=1 WHERE token=?", (token,))
    conn.commit()
    conn.close()
    log_audit_event("PASSWORD_RESET", status="SUCCESS", user_id=row["user_id"], ip_address=request.remote_addr)
    return jsonify({"success": True, "message": "Password updated successfully"})


@app.route("/api/auth/refresh", methods=["POST"])
def auth_refresh():
    body = request.get_json(silent=True) or {}
    refresh_token = body.get("refresh_token")
    if not refresh_token:
        return jsonify({"error": "refresh_token is required"}), 400
    try:
        payload = decode_jwt(refresh_token, expected_type="refresh")
        conn = get_db()
        row = conn.execute("SELECT * FROM users WHERE id=?", (payload["sub"],)).fetchone()
        conn.close()
        if not row or row["revoked_at"] is not None:
            return jsonify({"error": "User invalid or revoked"}), 403
        return jsonify(issue_tokens(dict(row)))
    except Exception as e:
        return jsonify({"error": str(e)}), 401


@app.route("/api/auth/me", methods=["GET"])
@require_auth
def auth_me():
    u = g.current_user
    return jsonify({
        "id": u["id"], "user_id": u["id"], "name": u["name"], "email": u.get("email"),
        "role": u["role"], "org_id": u.get("org_id", DEFAULT_ORG_ID), "public_key": u["public_key"],
    })


@app.route("/api/users/register", methods=["POST"])
@require_role("ADMIN")
def register_user():
    body = request.get_json(silent=True) or {}
    name = body.get("name")
    email = (body.get("email") or "").strip().lower() or None
    password = body.get("password")
    role = (body.get("role") or "CUSTODIAN").upper()
    passphrase = body.get("passphrase")
    algo = body.get("algo", "ed25519")
    if not name:
        return jsonify({"error": "name is required"}), 400
    if role not in VALID_ROLES:
        return jsonify({"error": f"Invalid role. Must be one of {VALID_ROLES}"}), 400

    user_id = str(uuid.uuid4())
    priv, pub = generate_keypair(algo=algo)

    if passphrase:
        enc_envelope = encrypt_private_key_with_passphrase(priv, user_id, passphrase)
        kdf_mode = "Argon2id"
    else:
        PRIVATE_KEYS[user_id] = priv
        enc_envelope = encrypt_private_key_envelope(priv, user_id)
        kdf_mode = "server_master_key"

    pw_hash = hash_password(password) if password else None
    conn = get_db()
    try:
        conn.execute(
            """INSERT INTO users (id, name, email, password_hash, role, org_id, public_key, private_key, revoked_at, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)""",
            (user_id, name, email, pw_hash, role, g.current_user.get("org_id", DEFAULT_ORG_ID), pubkey_to_str(pub), enc_envelope, time.time()),
        )
        conn.commit()
    except Exception as e:
        conn.close()
        return jsonify({"error": str(e)}), 409
    conn.close()
    log_audit_event(
        "USER_PROVISIONED", status="SUCCESS", user_id=g.current_user["id"],
        user_email=g.current_user.get("email"), role=g.current_user["role"],
        resource_type="user", resource_id=user_id, details=f"Provisioned {name} as {role}",
        ip_address=request.remote_addr,
    )
    return jsonify({
        "user_id": user_id,
        "name": name,
        "email": email,
        "role": role,
        "public_key": pubkey_to_str(pub),
        "kdf": kdf_mode,
        "algo": algo,
    })


@app.route("/api/users/<user_id>/role", methods=["PATCH"])
@require_role("ADMIN")
def update_user_role(user_id):
    body = request.get_json(silent=True) or {}
    new_role = (body.get("role") or "").upper()
    if new_role not in VALID_ROLES:
        return jsonify({"error": f"Invalid role. Must be one of {VALID_ROLES}"}), 400
    conn = get_db()
    user = conn.execute("SELECT id, role FROM users WHERE id=?", (user_id,)).fetchone()
    if not user:
        conn.close()
        return jsonify({"error": "user not found"}), 404
    conn.execute("UPDATE users SET role=? WHERE id=?", (new_role, user_id))
    conn.commit()
    conn.close()
    log_audit_event(
        "ROLE_UPDATED", status="SUCCESS", user_id=g.current_user["id"],
        user_email=g.current_user.get("email"), role=g.current_user["role"],
        resource_type="user", resource_id=user_id, details=f"{user['role']} -> {new_role}",
        ip_address=request.remote_addr,
    )
    return jsonify({"success": True, "user_id": user_id, "role": new_role})


@app.route("/api/users/<user_id>/revoke", methods=["POST"])
@require_auth
def revoke_user_key(user_id):
    if g.current_user["role"] != "ADMIN" and g.current_user["id"] != user_id:
        return jsonify({"error": "Forbidden: only ADMIN or key owner can revoke"}), 403
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not user:
        conn.close()
        return jsonify({"error": "user not found"}), 404
    revoked_ts = time.time()
    conn.execute("UPDATE users SET revoked_at=? WHERE id=?", (revoked_ts, user_id))
    conn.commit()
    conn.close()
    PRIVATE_KEYS.pop(user_id, None)
    log_audit_event(
        "KEY_REVOKED", status="SUCCESS", user_id=g.current_user["id"],
        user_email=g.current_user.get("email"), role=g.current_user["role"],
        resource_type="user", resource_id=user_id, ip_address=request.remote_addr,
    )
    return jsonify({"success": True, "user_id": user_id, "revoked_at": revoked_ts})


@app.route("/api/users/<user_id>/rotate", methods=["POST"])
@require_auth
def rotate_user_key(user_id):
    if g.current_user["role"] != "ADMIN" and g.current_user["id"] != user_id:
        return jsonify({"error": "Forbidden: only ADMIN or key owner can rotate"}), 403
    body = request.get_json(silent=True) or {}
    old_passphrase = body.get("old_passphrase") or body.get("passphrase")
    new_passphrase = body.get("new_passphrase") or old_passphrase
    algo = body.get("algo", "ed25519")

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not user:
        conn.close()
        return jsonify({"error": "user not found"}), 404
    conn.close()

    try:
        old_priv = _get_private_key(user_id, passphrase=old_passphrase)
    except (ValueError, PermissionError) as e:
        return jsonify({"error": str(e)}), 403

    old_pub_str = user["public_key"]
    new_priv, new_pub = generate_keypair(algo=algo)
    new_pub_str = pubkey_to_str(new_pub)
    rotated_at = time.time()

    transition_payload = f"{user_id}|{old_pub_str}|{new_pub_str}|{rotated_at}".encode("utf-8")
    if isinstance(old_priv, dict):
        transition_sig = old_priv["ed25519"].sign(transition_payload).hex()
    else:
        transition_sig = old_priv.sign(transition_payload).hex()

    if new_passphrase:
        enc_envelope = encrypt_private_key_with_passphrase(new_priv, user_id, new_passphrase)
        PRIVATE_KEYS.pop(user_id, None)
    else:
        enc_envelope = encrypt_private_key_envelope(new_priv, user_id)
        PRIVATE_KEYS[user_id] = new_priv

    rotation_id = str(uuid.uuid4())
    conn = get_db()
    conn.execute(
        "INSERT INTO key_rotations (rotation_id, user_id, old_public_key, new_public_key, rotated_at, transition_signature) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (rotation_id, user_id, old_pub_str, new_pub_str, rotated_at, transition_sig),
    )
    conn.execute("UPDATE users SET public_key=?, private_key=? WHERE id=?", (new_pub_str, enc_envelope, user_id))
    conn.commit()
    conn.close()
    log_audit_event(
        "KEY_ROTATED", status="SUCCESS", user_id=g.current_user["id"],
        user_email=g.current_user.get("email"), role=g.current_user["role"],
        resource_type="user", resource_id=user_id, ip_address=request.remote_addr,
    )
    return jsonify({
        "success": True,
        "rotation_id": rotation_id,
        "user_id": user_id,
        "new_public_key": new_pub_str,
        "rotated_at": rotated_at,
    })


@app.route("/api/users", methods=["GET"])
@require_auth
def list_users():
    org_id = g.current_user.get("org_id", DEFAULT_ORG_ID)
    conn = get_db()
    rows = conn.execute(
        "SELECT id, name, email, role, org_id, public_key, revoked_at, created_at FROM users WHERE org_id=? ORDER BY created_at DESC",
        (org_id,),
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/cases", methods=["POST"])
@require_role("ADMIN", "EXAMINER")
def create_case():
    body = request.get_json(silent=True) or {}
    title = (body.get("title") or "").strip()
    description = (body.get("description") or "").strip()
    if not title:
        return jsonify({"error": "title is required"}), 400
    case_id = str(uuid.uuid4())
    now_ts = time.time()
    org_id = g.current_user.get("org_id", DEFAULT_ORG_ID)
    conn = get_db()
    conn.execute(
        "INSERT INTO cases (id, org_id, title, description, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (case_id, org_id, title, description, g.current_user["id"], now_ts),
    )
    conn.commit()
    conn.close()
    log_audit_event(
        "CASE_CREATED", status="SUCCESS", user_id=g.current_user["id"],
        user_email=g.current_user.get("email"), role=g.current_user["role"],
        resource_type="case", resource_id=case_id, details=title, ip_address=request.remote_addr,
    )
    return jsonify({"case_id": case_id, "title": title, "description": description, "org_id": org_id})


@app.route("/api/cases", methods=["GET"])
@require_auth
def list_cases():
    org_id = g.current_user.get("org_id", DEFAULT_ORG_ID)
    conn = get_db()
    if g.current_user["role"] == "CUSTODIAN":
        rows = conn.execute(
            """SELECT DISTINCT c.* FROM cases c
               LEFT JOIN case_assignments ca ON c.id = ca.case_id
               WHERE c.org_id=? AND (ca.user_id=? OR c.created_by=?)
               ORDER BY c.created_at DESC""",
            (org_id, g.current_user["id"], g.current_user["id"]),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM cases WHERE org_id=? ORDER BY created_at DESC", (org_id,)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/cases/<case_id>/assign", methods=["POST"])
@require_role("ADMIN", "EXAMINER")
def assign_case_user(case_id):
    body = request.get_json(silent=True) or {}
    user_id = body.get("user_id")
    case_role = (body.get("case_role") or "CUSTODIAN").upper()
    if not user_id:
        return jsonify({"error": "user_id is required"}), 400
    conn = get_db()
    c_row = conn.execute("SELECT id FROM cases WHERE id=?", (case_id,)).fetchone()
    u_row = conn.execute("SELECT id FROM users WHERE id=?", (user_id,)).fetchone()
    if not c_row or not u_row:
        conn.close()
        return jsonify({"error": "case or user not found"}), 404
    conn.execute(
        """INSERT INTO case_assignments (case_id, user_id, case_role, assigned_at)
           VALUES (?, ?, ?, ?)
           ON CONFLICT(case_id, user_id) DO UPDATE SET case_role=excluded.case_role, assigned_at=excluded.assigned_at""",
        (case_id, user_id, case_role, time.time()),
    )
    conn.commit()
    conn.close()
    log_audit_event(
        "CASE_ASSIGNED", status="SUCCESS", user_id=g.current_user["id"],
        user_email=g.current_user.get("email"), role=g.current_user["role"],
        resource_type="case", resource_id=case_id, details=f"Assigned user {user_id} as {case_role}",
        ip_address=request.remote_addr,
    )
    return jsonify({"success": True, "case_id": case_id, "user_id": user_id, "case_role": case_role})


def _extract_iso_27037_meta(body: dict = None) -> Optional[dict]:
    """Extracts optional ISO/IEC 27037 chain-of-custody fields from form or JSON payload."""
    b = body if isinstance(body, dict) else {}
    badge = (request.form.get("investigator_badge") or b.get("investigator_badge") or "").strip()
    location = (request.form.get("custody_location") or b.get("custody_location") or "").strip()
    tool = (request.form.get("acquisition_tool") or b.get("acquisition_tool") or "").strip()
    if not (badge or location or tool):
        return None
    return {
        "standard": "ISO/IEC 27037",
        "investigator_badge": badge or None,
        "custody_location": location or None,
        "acquisition_tool": tool or None,
    }


@app.route("/api/files/upload", methods=["POST"])
@require_role("ADMIN", "EXAMINER", "CUSTODIAN")
def upload_file():
    actor_id = request.form.get("actor_id") or g.current_user["id"]
    if g.current_user["role"] != "ADMIN" and actor_id != g.current_user["id"]:
        return jsonify({"error": "Forbidden: cannot upload on behalf of another actor"}), 403
    passphrase = request.form.get("passphrase")
    case_id = request.form.get("case_id") or None
    uploaded = request.files.get("file")
    if not actor_id or not uploaded:
        return jsonify({"error": "actor_id and file are required"}), 400
    try:
        priv = _get_private_key(actor_id, passphrase=passphrase)
    except PermissionError as e:
        return jsonify({"error": str(e)}), 403
    except ValueError as e:
        return jsonify({"error": str(e)}), 401
    if priv is None:
        return jsonify({"error": "unknown actor_id — register first"}), 400

    file_bytes = uploaded.read()
    safe_name = _safe_filename(uploaded.filename)
    file_id = str(uuid.uuid4())
    storage_key = STORAGE.save_evidence(f"{file_id}_{safe_name}", file_bytes)

    content_hash = hash_file_bytes(file_bytes)
    async_tsa = os.environ.get("DARCA_ASYNC_TSA", "false").lower() == "true"

    upload_meta = {"filename": safe_name}
    iso_meta = _extract_iso_27037_meta()
    if iso_meta:
        upload_meta["iso_27037"] = iso_meta

    record = create_record(
        file_id=file_id, file_content_hash=content_hash,
        prev_record_hash=None, action_type="CREATE",
        actor_id=actor_id, private_key=priv,
        metadata=upload_meta,
        file_bytes=file_bytes, filename=safe_name,
        request_tsa=(not async_tsa)
    )

    org_id = g.current_user.get("org_id", DEFAULT_ORG_ID)
    conn = get_db()
    conn.execute(
        "INSERT INTO files (id, original_filename, created_at, org_id, case_id, uploaded_by, storage_key, latest_storage_key, size_bytes) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (file_id, safe_name, time.time(), org_id, case_id, g.current_user["id"], storage_key, None, len(file_bytes)),
    )
    _insert_record(conn, record)
    conn.commit()
    conn.close()

    tsa_job_id = None
    if async_tsa:
        tsa_job_id = submit_job("tsa_notarize", async_notarize_record, get_db, record["record_hash"])

    log_audit_event(
        "EVIDENCE_CREATE", status="SUCCESS", user_id=g.current_user["id"],
        user_email=g.current_user.get("email"), role=g.current_user["role"],
        org_id=org_id, resource_type="file", resource_id=file_id,
        details=f"filename={safe_name}, case_id={case_id}", ip_address=request.remote_addr,
    )
    return jsonify({"file_id": file_id, "record_hash": record["record_hash"], "tsa_job_id": tsa_job_id})


@app.route("/api/files", methods=["GET"])
@require_auth
def list_files():
    org_id = g.current_user.get("org_id", DEFAULT_ORG_ID)
    conn = get_db()
    rows = conn.execute("SELECT * FROM files WHERE org_id=? ORDER BY created_at DESC", (org_id,)).fetchall()
    files_list = []
    for r in rows:
        fdict = dict(r)
        if not check_file_access(g.current_user, fdict):
            continue
        _, latest_name = _resolve_file_bytes(fdict["id"], None)
        if latest_name:
            fdict["latest_resolved_filename"] = latest_name
        files_list.append(fdict)
    conn.close()
    return jsonify(files_list)


def is_image_file(filename: str = None, file_bytes: bytes = None) -> bool:
    """Accurately determines whether a file is an image based on extension and magic bytes.
    Rejects text files, documents, and non-image formats."""
    if filename:
        ext = os.path.splitext(filename)[1].lower()
        if ext in (".txt", ".md", ".json", ".csv", ".xml", ".pdf", ".docx", ".html", ".js", ".py", ".c", ".cpp"):
            return False
        if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tiff", ".tif", ".ico"):
            return True
    if file_bytes:
        if (file_bytes.startswith(b"\x89PNG\r\n\x1a\n") or
            file_bytes.startswith(b"\xff\xd8\xff") or
            (file_bytes.startswith(b"RIFF") and b"WEBP" in file_bytes[:16]) or
            file_bytes.startswith(b"BM") or
            file_bytes.startswith(b"GIF8")):
            return True
    return False


def _get_authorized_file(file_id: str):
    """Fetches file row and enforces org + case-level RBAC access."""
    conn = get_db()
    row = conn.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
    conn.close()
    if not row:
        return None, (jsonify({"error": "file not found"}), 404)
    fdict = dict(row)
    if not check_file_access(g.current_user, fdict):
        log_audit_event(
            "FILE_ACCESS_DENIED", status="FORBIDDEN", user_id=g.current_user["id"],
            user_email=g.current_user.get("email"), role=g.current_user["role"],
            resource_type="file", resource_id=file_id, ip_address=request.remote_addr,
        )
        return None, (jsonify({"error": "Forbidden: you do not have access to this case/evidence item"}), 403)
    return fdict, None


@app.route("/api/files/<file_id>/action", methods=["POST"])
@require_role("ADMIN", "EXAMINER", "CUSTODIAN")
def file_action(file_id):
    """Handles both MODIFY (re-upload same file_id) and TRANSFER (custody change,
    same content, new actor)."""
    _, err_resp = _get_authorized_file(file_id)
    if err_resp:
        return err_resp
    actor_id = request.form.get("actor_id") or g.current_user["id"]
    passphrase = request.form.get("passphrase")
    action_type = request.form.get("action_type")
    declared_transformation = request.form.get("declared_transformation")
    uploaded = request.files.get("file")
    manifest_raw = request.form.get("editorial_manifest")

    if request.is_json:
        body = request.get_json() or {}
        actor_id = request.form.get("actor_id") or body.get("actor_id") or g.current_user["id"]
        passphrase = passphrase or body.get("passphrase")
        action_type = action_type or body.get("action_type")
        declared_transformation = declared_transformation or body.get("declared_transformation")
        manifest_raw = manifest_raw or body.get("editorial_manifest")

    if g.current_user["role"] != "ADMIN" and actor_id != g.current_user["id"]:
        return jsonify({"error": "Forbidden: cannot sign custody actions on behalf of another actor"}), 403

    editorial_manifest = None
    if manifest_raw:
        if isinstance(manifest_raw, str):
            try:
                editorial_manifest = json.loads(manifest_raw)
            except json.JSONDecodeError:
                return jsonify({"error": "editorial_manifest must be valid JSON"}), 400
        elif isinstance(manifest_raw, dict):
            editorial_manifest = manifest_raw

    if editorial_manifest:
        is_valid, err_msg = validate_editorial_manifest(editorial_manifest)
        if not is_valid:
            return jsonify({"error": f"Invalid editorial_manifest: {err_msg}"}), 400
        if not declared_transformation:
            declared_transformation = "Authorized Editorial Transformation (Crop/Redact/Recompress)"

    if not actor_id or not action_type:
        return jsonify({"error": "actor_id and action_type are required"}), 400
    try:
        priv = _get_private_key(actor_id, passphrase=passphrase)
    except PermissionError as e:
        return jsonify({"error": str(e)}), 403
    except ValueError as e:
        return jsonify({"error": str(e)}), 401
    if priv is None:
        return jsonify({"error": "unknown actor_id — register first"}), 400
    if action_type not in ("MODIFY", "TRANSFER"):
        return jsonify({"error": "action_type must be MODIFY or TRANSFER"}), 400

    conn = get_db()
    prev = conn.execute(
        "SELECT * FROM ledger_records WHERE file_id=? ORDER BY timestamp DESC LIMIT 1",
        (file_id,)
    ).fetchone()

    if prev is None:
        conn.close()
        return jsonify({"error": "file not found"}), 404

    action_meta = {}
    if editorial_manifest:
        action_meta["editorial_manifest"] = editorial_manifest

    if action_type == "TRANSFER":
        # TRANSFER: custody changes hands, but file content MUST remain identical
        if uploaded:
            uploaded_bytes = uploaded.read()
            uploaded_hash = hash_file_bytes(uploaded_bytes)
            if uploaded_hash != prev["file_content_hash"]:
                conn.close()
                return jsonify({
                    "error": "Cannot alter file content during a TRANSFER action. "
                             "A TRANSFER only reassigns custodianship while preserving identical file content. "
                             "To record modified or edited file content, select MODIFY."
                }), 400
        content_hash = prev["file_content_hash"]
    elif action_type == "MODIFY":
        if not uploaded:
            conn.close()
            return jsonify({"error": "MODIFY requires uploading the new file version."}), 400
        file_bytes = uploaded.read()
        content_hash = hash_file_bytes(file_bytes)
        for key in STORAGE.list_evidence_keys(prefix=f"{file_id}_"):
            if key.startswith(f"{file_id}_latest_") or key.startswith(f"{file_id}_redacted_"):
                STORAGE.delete_evidence(key)
        safe_name = _safe_filename(uploaded.filename)
        latest_key = STORAGE.save_evidence(f"{file_id}_latest_{safe_name}", file_bytes)
        conn.execute("UPDATE files SET latest_storage_key=? WHERE id=?", (latest_key, file_id))
        action_meta["filename"] = safe_name

    iso_meta = _extract_iso_27037_meta(body if request.is_json else None)
    if iso_meta:
        action_meta["iso_27037"] = iso_meta

    record = create_record(
        file_id=file_id, file_content_hash=content_hash,
        prev_record_hash=prev["record_hash"], action_type=action_type,
        actor_id=actor_id, private_key=priv,
        declared_transformation=declared_transformation,
        metadata=action_meta,
        request_tsa=True,
        editorial_manifest=editorial_manifest,
        file_bytes=file_bytes if action_type == "MODIFY" else None,
        filename=uploaded.filename if (action_type == "MODIFY" and uploaded) else None
    )
    _insert_record(conn, record)
    conn.commit()
    conn.close()
    return jsonify({"record_hash": record["record_hash"]})


def _resolve_original_file(file_id: str) -> tuple:
    """Helper to return (file_bytes, filename) of the original genesis file from STORAGE."""
    try:
        conn = get_db()
        row = conn.execute("SELECT original_filename, storage_key FROM files WHERE id=?", (file_id,)).fetchone()
        conn.close()
        if row and row["storage_key"]:
            data = STORAGE.read_evidence(row["storage_key"])
            if data is not None:
                return data, row["original_filename"]
        for key in STORAGE.list_evidence_keys(prefix=f"{file_id}_"):
            if not (
                key.startswith(f"{file_id}_latest_") or
                key.startswith(f"{file_id}_tampered_") or
                key.startswith(f"{file_id}_redacted_")
            ):
                data = STORAGE.read_evidence(key)
                if data is not None:
                    return data, key[len(f"{file_id}_"):]
    except Exception:
        pass
    return None, None


def _resolve_original_bytes(file_id: str) -> Optional[bytes]:
    """Helper to return original genesis file bytes from disk for differential analysis."""
    return _resolve_original_file(file_id)[0]


def _resolve_file_bytes(file_id: str, uploaded) -> tuple:
    """Helper to return (file_bytes, filename) from uploaded file or latest/tampered file on disk."""
    if uploaded:
        file_bytes = uploaded.read()
        filename = uploaded.filename
        return file_bytes, filename

    # Look for latest_storage_key in DB first (S3/cloud-ready)
    try:
        conn = get_db()
        row = conn.execute("SELECT original_filename, storage_key, latest_storage_key FROM files WHERE id=?", (file_id,)).fetchone()
        conn.close()
        if row and row["latest_storage_key"]:
            data = STORAGE.read_evidence(row["latest_storage_key"])
            if data is not None:
                lkey = row["latest_storage_key"]
                for pfx in (f"{file_id}_latest_", f"{file_id}_redacted_", f"{file_id}_tampered_"):
                    if lkey.startswith(pfx):
                        return data, lkey[len(pfx):]
                return data, row["original_filename"]
    except Exception:
        pass

    # Fallback: scan STORAGE keys for _latest_, _tampered_, _redacted_, or genesis
    for pfx in (f"{file_id}_latest_", f"{file_id}_tampered_", f"{file_id}_redacted_"):
        for key in STORAGE.list_evidence_keys(prefix=pfx):
            data = STORAGE.read_evidence(key)
            if data is not None:
                return data, key[len(pfx):]

    return _resolve_original_file(file_id)


@app.route("/api/files/<file_id>/verify", methods=["POST"])
@require_auth
def verify_file(file_id):
    """POST a file to test tamper, OR omit file to automatically verify."""
    _, err_resp = _get_authorized_file(file_id)
    if err_resp:
        return err_resp
    # 1. Resolve original genesis file (Target asset evaluated)
    orig_bytes, orig_filename = _resolve_original_file(file_id)

    # 2. Resolve comparison file (uploaded candidate or last file in the system on disk)
    uploaded = request.files.get("file")
    if uploaded:
        file_bytes = uploaded.read()
        filename = uploaded.filename
    else:
        file_bytes, filename = _resolve_file_bytes(file_id, None)
        if not file_bytes:
            file_bytes, filename = orig_bytes, orig_filename

    if file_bytes is None:
        return jsonify({"error": "No file uploaded and no registered file found for this ID"}), 400

    current_hash = hash_file_bytes(file_bytes)
    orig_hash = hash_file_bytes(orig_bytes) if orig_bytes else current_hash

    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM ledger_records WHERE file_id=? ORDER BY timestamp ASC",
        (file_id,)
    ).fetchall()
    users = conn.execute("SELECT * FROM users").fetchall()
    rot_rows = conn.execute("SELECT * FROM key_rotations ORDER BY rotated_at ASC").fetchall()
    conn.close()

    public_keys = {}
    for u in users:
        pk = safe_pubkey_from_str(u["public_key"])
        if pk is not None:
            public_keys[u["id"]] = pk
    revoked_at_map = {u["id"]: u["revoked_at"] for u in users}   # None if not revoked
    actor_names = {u["id"]: u["name"] for u in users}
    key_rotations = {}
    for rot in rot_rows:
        uid = rot["user_id"]
        old_pk = safe_pubkey_from_str(rot["old_public_key"])
        if old_pk is not None:
            key_rotations.setdefault(uid, []).append({
                "old_public_key": old_pk,
                "rotated_at": rot["rotated_at"],
            })

    # metadata is stored as a JSON string in SQLite — deserialize back to dict
    records = []
    for r in rows:
        rec = dict(r)
        if isinstance(rec.get("metadata"), str):
            try:
                rec["metadata"] = json.loads(rec["metadata"])
            except (json.JSONDecodeError, TypeError):
                rec["metadata"] = {}
        if isinstance(rec.get("metadata"), dict) and "_mldsa_signature" in rec["metadata"]:
            rec["mldsa_signature"] = rec["metadata"]["_mldsa_signature"]
        records.append(rec)

    result = verify_chain(records, public_keys, current_hash, revoked_at_map,
                          current_file_bytes=file_bytes, filename=filename,
                          original_file_bytes=orig_bytes, key_rotations=key_rotations)

    # Target is the original file as requested
    result["verified_filename"] = orig_filename or filename
    result["target_filename"] = orig_filename or filename
    result["target_hash"] = orig_hash
    result["evaluated_latest_filename"] = filename
    result["evaluated_hash"] = current_hash
    result["current_hash"] = current_hash
    result["is_image"] = is_image_file(orig_filename or filename, orig_bytes or file_bytes)

    # Strictly suppress NLP assessment and document segments for image files
    if result["is_image"]:
        result["semantic_assessment"] = None
        result["tampered_segments"] = []

    # Locate editorial manifest in custody chain if present
    editorial_manifest = None
    for rec in reversed(records):
        if isinstance(rec.get("metadata"), dict) and rec["metadata"].get("editorial_manifest"):
            editorial_manifest = rec["metadata"]["editorial_manifest"]
            break
    result["editorial_manifest"] = editorial_manifest

    # Phase 3: Explicit editorial transform and forgery diagnostics (strictly only for editorial manifest evals)
    is_editorial_eval = (
        result.get("status") == "VERIFIED_EDITORIAL_TRANSFORM" or
        result.get("tamper_type") in ("CONTENT_FORGERY_DETECTED", "UNAUTHORIZED_SEMANTIC_ALTERATION")
    )
    result["is_authorized_edit"] = (result.get("status") == "VERIFIED_EDITORIAL_TRANSFORM")
    if is_editorial_eval:
        result["crop_coordinates"] = result.get("aligned_crop")
        result["forgery_ratio"] = result.get("forgery_ratio", 0.0)
        result["forgery_percent"] = result.get("forgery_percent", 0.0)
        result["forged_regions"] = result.get("forged_regions", [])
    else:
        result.pop("forgery_ratio", None)
        result.pop("forgery_percent", None)
        result.pop("forged_regions", None)
        result.pop("crop_coordinates", None)
        result.pop("diff_heatmap_b64", None)
        result.pop("aligned_crop", None)

    # Check modifications from Genesis original
    if orig_bytes and file_bytes and orig_bytes != file_bytes:
        result["is_modified_from_genesis"] = True
    if any(r.get("action_type") in ("MODIFY", "REDACT") for r in records):
        result["is_modified_from_genesis"] = True
    if "modified_hops" not in result:
        result["modified_hops"] = [i + 1 for i, r in enumerate(records) if r.get("action_type") in ("MODIFY", "REDACT")]

    # Annotate with human-readable actor name so the frontend can display it
    if not result.get("valid") and "actor_id" in result:
        result["actor_name"] = actor_names.get(result["actor_id"], result["actor_id"])

    # On success, include the ordered list of unique actors for display
    if result.get("valid"):
        seen, unique_actors = set(), []
        for rec in records:
            if rec["actor_id"] not in seen:
                seen.add(rec["actor_id"])
                unique_actors.append({
                    "id": rec["actor_id"],
                    "name": actor_names.get(rec["actor_id"], rec["actor_id"])
                })
        result["unique_actors"] = unique_actors

    if result.get("status") == "TAMPERED":
        _METRICS["tamper_detected"] += 1
        _dispatch_webhook("TAMPERED", {"file_id": file_id, "tamper_type": result.get("tamper_type"), "reason": result.get("reason")})

    return jsonify(result)


@app.route("/api/files/<file_id>/history", methods=["GET"])
@require_auth
def file_history(file_id):
    _, err_resp = _get_authorized_file(file_id)
    if err_resp:
        return err_resp
    conn = get_db()
    rows = conn.execute(
        "SELECT lr.*, u.name as actor_name, u.public_key as actor_public_key FROM ledger_records lr "
        "LEFT JOIN users u ON lr.actor_id = u.id "
        "WHERE lr.file_id=? ORDER BY lr.timestamp ASC",
        (file_id,)
    ).fetchall()
    conn.close()

    parsed_rows = []
    for r in rows:
        rec = dict(r)
        if isinstance(rec.get("metadata"), str):
            try:
                rec["metadata"] = json.loads(rec["metadata"])
            except (json.JSONDecodeError, TypeError):
                rec["metadata"] = {}
        
        # Populate TSA certification and certificate info for UI rendering
        rfc_info = rec.get("rfc3161") or (isinstance(rec.get("metadata"), dict) and rec["metadata"].get("rfc3161"))
        if rfc_info:
            rec["tsa_certified_utc"] = rfc_info.get("certified_utc")
            rec["tsa_certified_ist"] = rfc_info.get("certified_ist")
            rec["tsa_cert_info"] = rfc_info.get("cert_info")
            rec["tsa_url"] = rfc_info.get("tsa_url")
            rec["tsa_serial"] = rfc_info.get("token_serial")
            rec["tsa_policy"] = rfc_info.get("tsa_policy")

        parsed_rows.append(rec)

    return jsonify(parsed_rows)


@app.route("/api/files/<file_id>", methods=["GET"])
@require_auth
def get_file_detail(file_id):
    """Return metadata for a single registered file including hop count."""
    fdict, err_resp = _get_authorized_file(file_id)
    if err_resp:
        return err_resp
    conn = get_db()
    hop_count = conn.execute(
        "SELECT COUNT(*) as cnt FROM ledger_records WHERE file_id=?", (file_id,)
    ).fetchone()["cnt"]
    conn.close()
    fdict["hop_count"] = hop_count
    return jsonify(fdict)


@app.route("/api/stats", methods=["GET"])
@require_auth
def get_stats():
    """Return system-wide statistics for the dashboard hero widget."""
    org_id = g.current_user.get("org_id", DEFAULT_ORG_ID)
    conn = get_db()
    total_files = conn.execute("SELECT COUNT(*) as cnt FROM files WHERE org_id=?", (org_id,)).fetchone()["cnt"]
    total_records = conn.execute(
        "SELECT COUNT(*) as cnt FROM ledger_records lr JOIN files f ON lr.file_id = f.id WHERE f.org_id=?",
        (org_id,),
    ).fetchone()["cnt"]
    total_custodians = conn.execute(
        "SELECT COUNT(*) as cnt FROM users WHERE org_id=? AND revoked_at IS NULL",
        (org_id,),
    ).fetchone()["cnt"]
    conn.close()
    return jsonify({
        "total_files": total_files,
        "total_records": total_records,
        "total_custodians": total_custodians
    })


@app.route("/api/files/<file_id>/redact", methods=["POST"])
@require_role("ADMIN", "EXAMINER", "CUSTODIAN")
def redact_file(file_id):
    """Zero-Knowledge Verifiable Redaction route."""
    _, err_resp = _get_authorized_file(file_id)
    if err_resp:
        return err_resp
    actor_id = request.form.get("actor_id") or g.current_user["id"]
    if g.current_user["role"] != "ADMIN" and actor_id != g.current_user["id"]:
        return jsonify({"error": "Forbidden: cannot redact on behalf of another actor"}), 403
    passphrase = request.form.get("passphrase")
    uploaded = request.files.get("file")
    if not actor_id or not uploaded:
        return jsonify({"error": "actor_id and file are required"}), 400
    try:
        priv = _get_private_key(actor_id, passphrase=passphrase)
    except PermissionError as e:
        return jsonify({"error": str(e)}), 403
    except ValueError as e:
        return jsonify({"error": str(e)}), 401
    if priv is None:
        return jsonify({"error": "unknown actor_id — register first"}), 400

    redacted_bytes = uploaded.read()
    redacted_hash = hash_file_bytes(redacted_bytes)

    orig_bytes, _ = _resolve_original_file(file_id)
    if not orig_bytes:
        return jsonify({"error": "Original file not found in storage"}), 404

    try:
        from zk_redaction import generate_redaction_proof
        proof_res = generate_redaction_proof(orig_bytes, redacted_bytes, uploaded.filename)
    except Exception as e:
        return jsonify({"error": f"Failed to generate zero-knowledge redaction proof: {str(e)}"}), 422

    conn = get_db()
    prev = conn.execute(
        "SELECT * FROM ledger_records WHERE file_id=? ORDER BY timestamp DESC LIMIT 1",
        (file_id,)
    ).fetchone()
    if prev is None:
        conn.close()
        return jsonify({"error": "file not found in ledger"}), 404

    safe_redacted_name = _safe_filename(uploaded.filename, fallback="redacted.txt")
    red_key = STORAGE.save_evidence(f"{file_id}_redacted_{safe_redacted_name}", redacted_bytes)
    conn.execute("UPDATE files SET latest_storage_key=? WHERE id=?", (red_key, file_id))

    record = create_record(
        file_id=file_id,
        file_content_hash=redacted_hash,
        prev_record_hash=prev["record_hash"],
        action_type="REDACT",
        actor_id=actor_id,
        private_key=priv,
        declared_transformation="Verifiable Zero-Knowledge Redaction",
        file_bytes=redacted_bytes,
        filename=safe_redacted_name,
        metadata={
            "redaction_proof": proof_res["proof"],
            "redacted_lines": proof_res["redacted_lines"]
        },
        request_tsa=True
    )
    _insert_record(conn, record)
    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "record_hash": record["record_hash"],
        "redacted_lines": proof_res["redacted_lines"],
        "status": "REDACTION_COMMITTED"
    })


@app.route("/api/files/<file_id>/frequency_analysis", methods=["POST"])
@rate_limit(max_requests=30, window_sec=60)
@require_role("ADMIN", "EXAMINER", "CUSTODIAN", "AUDITOR")
def frequency_analysis(file_id):
    """2D-FFT and Block-DCT forensic analysis route. Uses uploaded file or latest file version."""
    _, err_resp = _get_authorized_file(file_id)
    if err_resp:
        return err_resp
    uploaded = request.files.get("file")
    file_bytes, filename = _resolve_file_bytes(file_id, uploaded)
    if not file_bytes:
        return jsonify({"error": "No file found for frequency analysis"}), 400

    if not is_image_file(filename, file_bytes):
        return jsonify({"error": "Frequency domain forensics (2D-FFT and Block-DCT) are only applicable to image files."}), 400

    orig_bytes = _resolve_original_bytes(file_id)

    try:
        from frequency_forensics import compute_2d_fft_spectrum, compute_block_dct_splicing
        import base64
        fft_res = compute_2d_fft_spectrum(file_bytes)
        dct_res = compute_block_dct_splicing(file_bytes, original_bytes=orig_bytes)

        fft_b64 = "data:image/png;base64," + base64.b64encode(fft_res["fft_png_bytes"]).decode("ascii")
        dct_b64 = "data:image/png;base64," + base64.b64encode(dct_res["dct_png_bytes"]).decode("ascii")

        eval_hash = hash_file_bytes(file_bytes)
        ref_hash = hash_file_bytes(orig_bytes) if orig_bytes else None
        is_mod = bool(orig_bytes and eval_hash != ref_hash)

        return jsonify({
            "success": True,
            "ai_synthesis_probability": fft_res["ai_synthesis_probability"],
            "is_ai_suspect": fft_res["is_ai_suspect"],
            "fft_summary": fft_res["summary"],
            "splicing_detected": dct_res["splicing_detected"],
            "spliced_regions": dct_res["spliced_regions"],
            "dct_summary": dct_res["summary"],
            "calibrated_assessment": dct_res.get("calibrated_assessment"),
            "fft_image_data": fft_b64,
            "dct_image_data": dct_b64,
            "evaluated_filename": filename,
            "evaluated_hash": eval_hash,
            "reference_hash": ref_hash,
            "is_modified_from_genesis": is_mod
        })
    except Exception as e:
        return jsonify({"error": f"Frequency analysis failed: {str(e)}"}), 422


@app.route("/api/files/<file_id>/fft", methods=["POST"])
@require_role("ADMIN", "EXAMINER", "CUSTODIAN", "AUDITOR")
def get_fft_image(file_id):
    _, err_resp = _get_authorized_file(file_id)
    if err_resp:
        return err_resp
    uploaded = request.files.get("file")
    file_bytes, filename = _resolve_file_bytes(file_id, uploaded)
    if not file_bytes:
        return jsonify({"error": "file is required"}), 400
    if not is_image_file(filename, file_bytes):
        return jsonify({"error": "2D-FFT frequency forensics are only applicable to image files."}), 400
    try:
        from frequency_forensics import compute_2d_fft_spectrum
        fft_res = compute_2d_fft_spectrum(file_bytes)
        return send_file(io.BytesIO(fft_res["fft_png_bytes"]), mimetype="image/png")
    except Exception as e:
        return jsonify({"error": str(e)}), 422


@app.route("/api/files/<file_id>/dct", methods=["POST"])
@require_role("ADMIN", "EXAMINER", "CUSTODIAN", "AUDITOR")
def get_dct_image(file_id):
    _, err_resp = _get_authorized_file(file_id)
    if err_resp:
        return err_resp
    uploaded = request.files.get("file")
    file_bytes, filename = _resolve_file_bytes(file_id, uploaded)
    if not file_bytes:
        return jsonify({"error": "file is required"}), 400
    if not is_image_file(filename, file_bytes):
        return jsonify({"error": "Block-DCT splicing analysis is only applicable to image files."}), 400
    orig_bytes = _resolve_original_bytes(file_id)
    try:
        from frequency_forensics import compute_block_dct_splicing
        dct_res = compute_block_dct_splicing(file_bytes, original_bytes=orig_bytes)
        return send_file(io.BytesIO(dct_res["dct_png_bytes"]), mimetype="image/png")
    except Exception as e:
        return jsonify({"error": str(e)}), 422


@app.route("/api/files/<file_id>/ela", methods=["POST"])
@require_role("ADMIN", "EXAMINER", "CUSTODIAN", "AUDITOR")
def ela_analysis(file_id):
    """POST a file to get the ELA heatmap as a PNG image. Defaults to latest/tampered registered file if omitted."""
    _, err_resp = _get_authorized_file(file_id)
    if err_resp:
        return err_resp
    uploaded = request.files.get("file")
    file_bytes, filename = _resolve_file_bytes(file_id, uploaded)
    if not file_bytes:
        return jsonify({"error": "file is required"}), 400
    if not is_image_file(filename, file_bytes):
        return jsonify({"error": "Error Level Analysis (ELA) is only applicable to image files."}), 400
    fmt = detect_format(file_bytes, filename or "")
    if fmt != "JPEG":
        return jsonify({
            "error": (
                f"JPEG Error Level Analysis is restricted to JPEG images to prevent lossy quantization "
                f"contamination on {fmt} assets; use /api/files/{file_id}/forensics instead."
            ),
            "format": fmt,
            "ela_applicable": False,
        }), 400
    try:
        ela_bytes = compute_ela(file_bytes)
        resp = send_file(
            io.BytesIO(ela_bytes),
            mimetype="image/png",
            as_attachment=False
        )
        resp.headers["X-Evaluated-Filename"] = filename or "image.png"
        resp.headers["X-Evaluated-Hash"] = hash_file_bytes(file_bytes)
        resp.headers["Access-Control-Expose-Headers"] = "X-Evaluated-Filename, X-Evaluated-Hash"
        return resp
    except Exception as e:
        return jsonify({"error": f"ELA failed: {str(e)}"}), 422


@app.route("/api/files/<file_id>/lsb", methods=["POST"])
@require_role("ADMIN", "EXAMINER", "CUSTODIAN", "AUDITOR")
def lsb_analysis(file_id):
    """POST a file (or use latest registered asset) to extract the LSB steganography plane as PNG."""
    _, err_resp = _get_authorized_file(file_id)
    if err_resp:
        return err_resp
    uploaded = request.files.get("file")
    file_bytes, filename = _resolve_file_bytes(file_id, uploaded)
    if not file_bytes:
        return jsonify({"error": "file is required"}), 400
    if not is_image_file(filename, file_bytes):
        return jsonify({"error": "LSB plane extraction is only applicable to image files."}), 400
    try:
        lsb_res = compute_lsb_steganography(file_bytes)
        resp = send_file(io.BytesIO(lsb_res["lsb_png_bytes"]), mimetype="image/png", as_attachment=False)
        resp.headers["X-LSB-Entropy"] = str(lsb_res["lsb_entropy"])
        resp.headers["X-Stego-Suspect"] = str(lsb_res["stego_suspect"]).lower()
        resp.headers["Access-Control-Expose-Headers"] = "X-LSB-Entropy, X-Stego-Suspect"
        return resp
    except Exception as e:
        return jsonify({"error": f"LSB analysis failed: {str(e)}"}), 422


@app.route("/api/files/<file_id>/editorial_diff", methods=["GET", "POST"])
@require_role("ADMIN", "EXAMINER", "CUSTODIAN", "AUDITOR")
def get_editorial_diff_image(file_id):
    """Returns the forensic difference heatmap comparing the candidate/latest image against the genesis original."""
    _, err_resp = _get_authorized_file(file_id)
    if err_resp:
        return err_resp
    uploaded = request.files.get("file") if request.method == "POST" else None
    file_bytes, filename = _resolve_file_bytes(file_id, uploaded)
    if not file_bytes:
        return jsonify({"error": "file is required"}), 400
    if not is_image_file(filename, file_bytes):
        return jsonify({"error": "Editorial difference heatmap is only applicable to image files."}), 400
    orig_bytes = _resolve_original_bytes(file_id)
    if not orig_bytes:
        return jsonify({"error": "Original genesis asset not found for comparison."}), 404
    try:
        conn = get_db()
        rows = conn.execute("SELECT metadata FROM ledger_records WHERE file_id=? ORDER BY timestamp DESC", (file_id,)).fetchall()
        conn.close()
        manifest = None
        for r in rows:
            meta = json.loads(r["metadata"]) if isinstance(r["metadata"], str) else (r["metadata"] or {})
            if meta.get("editorial_manifest"):
                manifest = meta["editorial_manifest"]
                break
        from editorial_verifier import evaluate_editorial_transformation
        res = evaluate_editorial_transformation(orig_bytes, file_bytes, manifest)
        resp = send_file(io.BytesIO(res["diff_heatmap_png"]), mimetype="image/png")
        resp.headers["X-Forgery-Percent"] = str(res.get("forgery_percent", 0.0))
        resp.headers["X-Is-Legitimate"] = str(res.get("is_legitimate_transform", False))
        resp.headers["Access-Control-Expose-Headers"] = "X-Forgery-Percent, X-Is-Legitimate"
        return resp
    except Exception as e:
        return jsonify({"error": str(e)}), 422


@app.route("/api/health", methods=["GET"])
def health_check():
    """Liveness and readiness probe for cloud load balancers / Docker."""
    try:
        conn = get_db()
        conn.execute("SELECT 1").fetchone()
        conn.close()
        consistency = verify_ledger_consistency(raise_on_error=False)
        status_code = 200 if consistency.get("valid", True) else 503
        return jsonify({
            "status": "healthy" if status_code == 200 else "degraded",
            "database": "connected",
            "ledger_consistency": consistency.get("status"),
        }), status_code
    except Exception as e:
        return jsonify({"status": "unhealthy", "error": str(e)}), 503


@app.route("/api/reset", methods=["POST"])
def reset_system():
    """Clear all database tables, in-memory keys, checkpoints, and uploaded files for a clean redo."""
    if os.environ.get("DARCA_ENABLE_RESET", "true").lower() != "true" or os.environ.get("DARCA_ENV") == "production":
        return jsonify({"error": "System reset is disabled in this environment"}), 403
    conn = get_db()
    admin_exists = conn.execute("SELECT 1 FROM users WHERE role='ADMIN' AND password_hash IS NOT NULL LIMIT 1").fetchone()
    conn.close()
    if admin_exists:
        try:
            caller = get_current_user()
        except Exception:
            caller = None
        if not caller or caller.get("role") != "ADMIN":
            return jsonify({"error": "Forbidden: ADMIN authentication required to reset"}), 403

    conn = get_db()
    conn.execute("DELETE FROM webhooks")
    conn.execute("DELETE FROM password_resets")
    conn.execute("DELETE FROM jobs")
    conn.execute("DELETE FROM revoked_tokens")
    conn.execute("DELETE FROM audit_logs")
    conn.execute("DELETE FROM case_assignments")
    conn.execute("DELETE FROM cases")
    conn.execute("DELETE FROM key_rotations")
    conn.execute("DELETE FROM ledger_records")
    conn.execute("DELETE FROM files")
    conn.execute("DELETE FROM users")
    conn.commit()
    conn.close()

    # Clear in-memory demo keys and detached checkpoints
    PRIVATE_KEYS.clear()
    clear_checkpoints()

    # Clean evidence objects via STORAGE
    try:
        for key in STORAGE.list_evidence_keys():
            STORAGE.delete_evidence(key)
    except Exception:
        pass

    return jsonify({"success": True, "message": "System reset successfully. All files, records, checkpoints, and custodians cleared."})


@app.route("/api/ledger/checkpoint", methods=["POST"])
@require_role("ADMIN", "AUDITOR")
def trigger_checkpoint():
    """Manually creates a detached, digitally signed Epoch Checkpoint."""
    body = request.get_json(silent=True) or {}
    request_tsa = bool(body.get("request_tsa", True))
    conn = get_db()
    rows = conn.execute("SELECT record_hash, timestamp FROM ledger_records ORDER BY timestamp ASC, record_hash ASC").fetchall()
    conn.close()
    records = [dict(r) for r in rows]
    cp = create_checkpoint(records, request_tsa=request_tsa, storage=STORAGE)
    log_audit_event(
        "CHECKPOINT_CREATED", status="SUCCESS", user_id=g.current_user["id"],
        user_email=g.current_user.get("email"), role=g.current_user["role"],
        resource_type="checkpoint", resource_id=str(cp.get("epoch")), ip_address=request.remote_addr,
    )
    return jsonify({"success": True, "checkpoint": cp})


@app.route("/api/ledger/checkpoints", methods=["GET"])
@require_auth
def get_checkpoints():
    """Lists all detached checkpoints and verifies current ledger consistency."""
    consistency = verify_ledger_consistency(raise_on_error=False)
    return jsonify({
        "consistency": consistency,
        "checkpoints": list_checkpoints(),
    })


@app.route("/api/audit-logs", methods=["GET"])
@require_role("ADMIN", "AUDITOR")
def list_audit_logs():
    """Returns recent RBAC and security audit events for the organization."""
    org_id = g.current_user.get("org_id", DEFAULT_ORG_ID)
    limit = min(int(request.args.get("limit", "100")), 500)
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM audit_logs WHERE org_id=? ORDER BY timestamp DESC LIMIT ?",
        (org_id, limit),
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/jobs/<job_id>", methods=["GET"])
@require_auth
def job_status(job_id):
    """Returns status of an async background worker job (e.g. TSA notarization)."""
    job = get_job_status(get_db, job_id)
    if not job:
        return jsonify({"error": "job not found"}), 404
    return jsonify(job)


@app.route("/api/files/presign", methods=["POST"])
@require_role("ADMIN", "EXAMINER", "CUSTODIAN")
def presign_upload():
    """Returns a presigned S3 PUT URL (or local upload descriptor) for large-file intake."""
    body = request.get_json(silent=True) or {}
    filename = _safe_filename(body.get("filename") or "evidence.bin")
    content_type = body.get("content_type") or "application/octet-stream"
    file_id = str(uuid.uuid4())
    key = f"{file_id}_{filename}"
    presigned = STORAGE.generate_presigned_upload_url(key, content_type=content_type)
    presigned["file_id"] = file_id
    return jsonify(presigned)


@app.route("/api/files/presign/complete", methods=["POST"])
@require_role("ADMIN", "EXAMINER", "CUSTODIAN")
def presign_upload_complete():
    """Finalizes a direct-to-S3 presigned upload by hashing the stored object and committing the genesis block."""
    body = request.get_json(silent=True) or {}
    file_id = body.get("file_id") or str(uuid.uuid4())
    storage_key = body.get("storage_key")
    filename = _safe_filename(body.get("filename") or "evidence.bin")
    case_id = body.get("case_id") or None
    passphrase = body.get("passphrase")
    actor_id = body.get("actor_id") or g.current_user["id"]

    if g.current_user["role"] != "ADMIN" and actor_id != g.current_user["id"]:
        return jsonify({"error": "Forbidden: cannot upload on behalf of another actor"}), 403
    if not storage_key:
        return jsonify({"error": "storage_key is required"}), 400

    file_bytes = STORAGE.read_evidence(storage_key)
    if file_bytes is None:
        return jsonify({"error": "Uploaded object not found in storage"}), 404

    try:
        priv = _get_private_key(actor_id, passphrase=passphrase)
    except (PermissionError, ValueError) as e:
        return jsonify({"error": str(e)}), 401

    presign_meta = {"filename": filename, "presigned": True}
    iso_meta = _extract_iso_27037_meta(body)
    if iso_meta:
        presign_meta["iso_27037"] = iso_meta

    content_hash = hash_file_bytes(file_bytes)
    record = create_record(
        file_id=file_id, file_content_hash=content_hash,
        prev_record_hash=None, action_type="CREATE",
        actor_id=actor_id, private_key=priv,
        metadata=presign_meta,
        file_bytes=file_bytes, filename=filename,
        request_tsa=False,
    )

    org_id = g.current_user.get("org_id", DEFAULT_ORG_ID)
    conn = get_db()
    conn.execute(
        "INSERT INTO files (id, original_filename, created_at, org_id, case_id, uploaded_by, storage_key, size_bytes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (file_id, filename, time.time(), org_id, case_id, g.current_user["id"], storage_key, len(file_bytes)),
    )
    _insert_record(conn, record)
    conn.commit()
    conn.close()

    log_audit_event(
        "EVIDENCE_CREATE", status="SUCCESS", user_id=g.current_user["id"],
        user_email=g.current_user.get("email"), role=g.current_user["role"],
        org_id=org_id, resource_type="file", resource_id=file_id,
        details=f"presigned=true, storage_key={storage_key}", ip_address=request.remote_addr,
    )
    return jsonify({"file_id": file_id, "record_hash": record["record_hash"], "content_hash": content_hash})


@app.route("/api/files/batch", methods=["POST"])
@require_role("ADMIN", "EXAMINER", "CUSTODIAN")
def batch_upload_files():
    """Batch evidence intake: accepts multiple `files` or a single `.zip` archive."""
    import zipfile
    actor_id = request.form.get("actor_id") or g.current_user["id"]
    if g.current_user["role"] != "ADMIN" and actor_id != g.current_user["id"]:
        return jsonify({"error": "Forbidden: cannot upload on behalf of another actor"}), 403
    passphrase = request.form.get("passphrase")
    case_id = request.form.get("case_id") or None
    try:
        priv = _get_private_key(actor_id, passphrase=passphrase)
    except (PermissionError, ValueError) as e:
        return jsonify({"error": str(e)}), 401

    items = []
    uploaded_list = request.files.getlist("files") or ([request.files["file"]] if "file" in request.files else [])
    for up in uploaded_list:
        raw = up.read()
        if (up.filename or "").lower().endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
                for name in zf.namelist():
                    if not name.endswith("/"):
                        items.append((_safe_filename(os.path.basename(name)), zf.read(name)))
        else:
            items.append((_safe_filename(up.filename), raw))

    if not items:
        return jsonify({"error": "No files provided for batch intake"}), 400

    org_id = g.current_user.get("org_id", DEFAULT_ORG_ID)
    conn = get_db()
    results = []
    for safe_name, fbytes in items:
        fid = str(uuid.uuid4())
        skey = STORAGE.save_evidence(f"{fid}_{safe_name}", fbytes)
        rec = create_record(
            file_id=fid, file_content_hash=hash_file_bytes(fbytes),
            prev_record_hash=None, action_type="CREATE",
            actor_id=actor_id, private_key=priv,
            metadata={"filename": safe_name, "batch": True},
            file_bytes=fbytes, filename=safe_name, request_tsa=False,
        )
        conn.execute(
            "INSERT INTO files (id, original_filename, created_at, org_id, case_id, uploaded_by, storage_key, size_bytes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (fid, safe_name, time.time(), org_id, case_id, g.current_user["id"], skey, len(fbytes)),
        )
        _insert_record(conn, rec)
        results.append({"file_id": fid, "filename": safe_name, "record_hash": rec["record_hash"]})
    conn.commit()
    conn.close()
    log_audit_event(
        "BATCH_EVIDENCE_CREATE", status="SUCCESS", user_id=g.current_user["id"],
        user_email=g.current_user.get("email"), role=g.current_user["role"],
        org_id=org_id, details=f"count={len(results)}", ip_address=request.remote_addr,
    )
    return jsonify({"success": True, "count": len(results), "files": results})


@app.route("/api/cases/<case_id>/legal-hold", methods=["PATCH"])
@require_role("ADMIN", "EXAMINER")
def update_case_legal_hold(case_id):
    """Configures legal hold, retention_days, and archival status on a case."""
    body = request.get_json(silent=True) or {}
    conn = get_db()
    c_row = conn.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
    if not c_row:
        conn.close()
        return jsonify({"error": "case not found"}), 404
    legal_hold = int(bool(body.get("legal_hold", c_row["legal_hold"])))
    retention_days = int(body.get("retention_days", c_row["retention_days"]))
    archived = int(bool(body.get("archived", c_row["archived"])))
    conn.execute(
        "UPDATE cases SET legal_hold=?, retention_days=?, archived=? WHERE id=?",
        (legal_hold, retention_days, archived, case_id),
    )
    conn.commit()
    conn.close()
    log_audit_event(
        "CASE_LEGAL_HOLD_UPDATED", status="SUCCESS", user_id=g.current_user["id"],
        user_email=g.current_user.get("email"), role=g.current_user["role"],
        resource_type="case", resource_id=case_id,
        details=f"legal_hold={legal_hold}, retention_days={retention_days}, archived={archived}",
        ip_address=request.remote_addr,
    )
    return jsonify({"success": True, "case_id": case_id, "legal_hold": bool(legal_hold), "retention_days": retention_days, "archived": bool(archived)})


@app.route("/api/webhooks", methods=["GET", "POST"])
@require_role("ADMIN")
def manage_webhooks():
    org_id = g.current_user.get("org_id", DEFAULT_ORG_ID)
    if request.method == "GET":
        conn = get_db()
        rows = conn.execute("SELECT * FROM webhooks WHERE org_id=? ORDER BY created_at DESC", (org_id,)).fetchall()
        conn.close()
        return jsonify([dict(r) for r in rows])
    body = request.get_json(silent=True) or {}
    url = (body.get("url") or "").strip()
    events = body.get("events") or ["TAMPERED", "KEY_REVOKED", "ROLLBACK_ATTACK_DETECTED"]
    if not url.startswith("http"):
        return jsonify({"error": "Valid http(s) webhook url is required"}), 400
    wid = str(uuid.uuid4())
    conn = get_db()
    conn.execute(
        "INSERT INTO webhooks (id, org_id, url, events, created_at) VALUES (?, ?, ?, ?, ?)",
        (wid, org_id, url, json.dumps(events), time.time()),
    )
    conn.commit()
    conn.close()
    return jsonify({"id": wid, "url": url, "events": events})


@app.route("/metrics", methods=["GET"])
def prometheus_metrics():
    """Prometheus text exposition metrics endpoint."""
    cp_count = len(list_checkpoints())
    lines = [
        "# HELP darca_http_requests_total Total HTTP requests processed",
        "# TYPE darca_http_requests_total counter",
        f"darca_http_requests_total {_METRICS['requests_total']}",
        "# HELP darca_http_errors_total Total 4xx/5xx HTTP responses",
        "# TYPE darca_http_errors_total counter",
        f"darca_http_errors_total {_METRICS['errors_4xx_5xx']}",
        "# HELP darca_tamper_detected_total Total tamper detections",
        "# TYPE darca_tamper_detected_total counter",
        f"darca_tamper_detected_total {_METRICS['tamper_detected']}",
        "# HELP darca_checkpoints_total Total detached epoch checkpoints",
        "# TYPE darca_checkpoints_total gauge",
        f"darca_checkpoints_total {cp_count}",
    ]
    return "\n".join(lines) + "\n", 200, {"Content-Type": "text/plain; version=0.0.4"}


@app.route("/api/files/<file_id>/forensics", methods=["GET", "POST"])
@rate_limit(max_requests=30, window_sec=60)
@require_role("ADMIN", "EXAMINER", "CUSTODIAN", "AUDITOR")
def format_aware_forensics(file_id):
    """Format-Aware Forensic Dispatcher endpoint (JPEG, PNG, PDF, Generic)."""
    _, err_resp = _get_authorized_file(file_id)
    if err_resp:
        return err_resp
    uploaded = request.files.get("file") if request.method == "POST" else None
    file_bytes, filename = _resolve_file_bytes(file_id, uploaded)
    if not file_bytes:
        return jsonify({"error": "No file found for forensic analysis"}), 404
    orig_bytes = _resolve_original_bytes(file_id)
    include_visual = request.args.get("visual", "true").lower() != "false"
    res = dispatch_forensic_analysis(
        file_bytes,
        filename=filename or "",
        original_bytes=orig_bytes,
        include_visual_b64=include_visual,
    )
    res["file_id"] = file_id
    res["evaluated_filename"] = filename
    return jsonify(res)


@app.route("/api/files/<file_id>/dossier", methods=["GET"])
@require_role("ADMIN", "EXAMINER", "CUSTODIAN", "AUDITOR")
def download_forensic_dossier(file_id):
    """Generates and returns a court-admissible PDF/A-1b Forensic Dossier."""
    _, err_resp = _get_authorized_file(file_id)
    if err_resp:
        return err_resp
    orig_bytes, orig_filename = _resolve_original_file(file_id)
    if orig_bytes is None:
        return jsonify({"error": "Original file not found"}), 404

    conn = get_db()
    rows = conn.execute("SELECT * FROM ledger_records WHERE file_id=? ORDER BY timestamp ASC", (file_id,)).fetchall()
    users = conn.execute("SELECT * FROM users").fetchall()
    rot_rows = conn.execute("SELECT * FROM key_rotations ORDER BY rotated_at ASC").fetchall()
    conn.close()

    records = []
    for r in rows:
        rec = dict(r)
        if isinstance(rec.get("metadata"), str):
            try:
                rec["metadata"] = json.loads(rec["metadata"])
            except Exception:
                rec["metadata"] = {}
        if isinstance(rec.get("metadata"), dict) and "_mldsa_signature" in rec["metadata"]:
            rec["mldsa_signature"] = rec["metadata"]["_mldsa_signature"]
        records.append(rec)

    public_keys = {}
    for u in users:
        pk = safe_pubkey_from_str(u["public_key"])
        if pk is not None:
            public_keys[u["id"]] = pk
    revoked_at_map = {u["id"]: u["revoked_at"] for u in users}
    actors = {
        u["id"]: {"name": u["name"], "public_key": u["public_key"], "revoked_at": u["revoked_at"]}
        for u in users
    }
    key_rotations = {}
    for rot in rot_rows:
        old_pk = safe_pubkey_from_str(rot["old_public_key"])
        if old_pk is not None:
            key_rotations.setdefault(rot["user_id"], []).append({
                "old_public_key": old_pk,
                "rotated_at": rot["rotated_at"],
            })

    latest_bytes, latest_name = _resolve_file_bytes(file_id, None)
    eval_bytes = latest_bytes or orig_bytes
    ver_res = verify_chain(
        records, public_keys, hash_file_bytes(eval_bytes),
        revoked_at_map=revoked_at_map, current_file_bytes=eval_bytes,
        filename=latest_name or orig_filename, original_file_bytes=orig_bytes,
        key_rotations=key_rotations,
    )
    telemetry = dispatch_forensic_analysis(
        eval_bytes, filename=latest_name or orig_filename, original_bytes=orig_bytes, include_visual_b64=False
    )

    pdf_bytes = generate_forensic_dossier_pdf(
        file_id=file_id,
        original_filename=orig_filename or "evidence.bin",
        original_bytes=orig_bytes,
        records=records,
        actors=actors,
        verification_result=ver_res,
        forensic_telemetry=telemetry,
    )
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"forensic_dossier_{file_id[:8]}.pdf",
    )


@app.route("/api/files/<file_id>/verification_bundle", methods=["GET"])
@require_role("ADMIN", "EXAMINER", "CUSTODIAN", "AUDITOR")
def download_verification_bundle(file_id):
    """Generates and returns a self-contained .zip offline verification archive."""
    _, err_resp = _get_authorized_file(file_id)
    if err_resp:
        return err_resp
    orig_bytes, orig_filename = _resolve_original_file(file_id)
    if orig_bytes is None:
        return jsonify({"error": "Original file not found"}), 404

    conn = get_db()
    rows = conn.execute("SELECT * FROM ledger_records WHERE file_id=? ORDER BY timestamp ASC", (file_id,)).fetchall()
    users = conn.execute("SELECT * FROM users").fetchall()
    rot_rows = conn.execute("SELECT * FROM key_rotations ORDER BY rotated_at ASC").fetchall()
    conn.close()

    records = []
    for r in rows:
        rec = dict(r)
        if isinstance(rec.get("metadata"), str):
            try:
                rec["metadata"] = json.loads(rec["metadata"])
            except Exception:
                rec["metadata"] = {}
        if isinstance(rec.get("metadata"), dict) and "_mldsa_signature" in rec["metadata"]:
            rec["mldsa_signature"] = rec["metadata"]["_mldsa_signature"]
        records.append(rec)

    public_keys = {}
    for u in users:
        pk = safe_pubkey_from_str(u["public_key"])
        if pk is not None:
            public_keys[u["id"]] = pk
    revoked_at_map = {u["id"]: u["revoked_at"] for u in users}
    actors = {
        u["id"]: {"name": u["name"], "public_key": u["public_key"], "revoked_at": u["revoked_at"]}
        for u in users
    }
    key_rotations_dict = {}
    rot_list = [dict(rot) for rot in rot_rows]
    for rot in rot_rows:
        old_pk = safe_pubkey_from_str(rot["old_public_key"])
        if old_pk is not None:
            key_rotations_dict.setdefault(rot["user_id"], []).append({
                "old_public_key": old_pk,
                "rotated_at": rot["rotated_at"],
            })

    import copy
    ver_res = verify_chain(
        copy.deepcopy(records), public_keys, hash_file_bytes(orig_bytes),
        revoked_at_map=revoked_at_map, current_file_bytes=orig_bytes,
        filename=orig_filename, original_file_bytes=orig_bytes,
        key_rotations=key_rotations_dict,
    )
    telemetry = dispatch_forensic_analysis(orig_bytes, filename=orig_filename, include_visual_b64=False)
    dossier_pdf = generate_forensic_dossier_pdf(
        file_id=file_id,
        original_filename=orig_filename or "evidence.bin",
        original_bytes=orig_bytes,
        records=records,
        actors=actors,
        verification_result=ver_res,
        forensic_telemetry=telemetry,
    )

    zip_bytes = generate_verification_bundle_zip(
        file_id=file_id,
        original_filename=orig_filename or "evidence.bin",
        original_bytes=orig_bytes,
        records=records,
        actors=actors,
        key_rotations=rot_list,
        dossier_pdf_bytes=dossier_pdf,
    )
    return send_file(
        io.BytesIO(zip_bytes),
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"verification_bundle_{file_id[:8]}.zip",
    )


def _insert_record(conn, record):
    meta_to_store = dict(record.get("metadata") or {})
    if "mldsa_signature" in record:
        meta_to_store["_mldsa_signature"] = record["mldsa_signature"]
    conn.execute("""
        INSERT INTO ledger_records
        (record_hash, file_id, prev_record_hash, file_content_hash, action_type,
         actor_id, declared_transformation, timestamp, metadata, signature)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        record["record_hash"], record["file_id"], record["prev_record_hash"],
        record["file_content_hash"], record["action_type"], record["actor_id"],
        record.get("declared_transformation"), record["timestamp"],
        json.dumps(meta_to_store), record["signature"]
    ))
    cnt = conn.execute("SELECT COUNT(*) as cnt FROM ledger_records").fetchone()["cnt"]
    if cnt > 0 and cnt % 50 == 0:
        rows = conn.execute("SELECT record_hash, timestamp FROM ledger_records ORDER BY timestamp ASC, record_hash ASC").fetchall()
        create_checkpoint([dict(r) for r in rows], storage=STORAGE)


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG", "false").lower() == "true",
    )
