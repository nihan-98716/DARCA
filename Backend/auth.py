"""
DARC-X JWT Authentication, RBAC Middleware, Rate Limiting, & TOTP MFA
Implements:
- HS256 JWT issuance & verification (access + refresh tokens with `jti` revocation)
- Sliding-window rate limiter (@rate_limit)
- RFC 6238 TOTP MFA (generate_totp_secret, verify_totp, build_otpauth_uri)
- @require_auth and @require_role(...) decorators
- Object-level case & organization access checks
"""
import os
import json
import hmac
import time
import uuid
import struct
import base64
import hashlib
import threading
from collections import defaultdict, deque
from functools import wraps
from typing import Optional, Dict, Any

from flask import request, jsonify, g
from werkzeug.security import generate_password_hash, check_password_hash

from db import get_db, log_audit_event, DEFAULT_ORG_ID

ACCESS_TOKEN_TTL = int(os.environ.get("DARCA_ACCESS_TOKEN_TTL", "3600"))
REFRESH_TOKEN_TTL = int(os.environ.get("DARCA_REFRESH_TOKEN_TTL", "604800"))
_DEV_JWT_SECRET = "darca_dev_jwt_secret_change_in_production_2026"

_RATE_BUCKETS: Dict[str, deque] = defaultdict(deque)
_RATE_LOCK = threading.Lock()


def _get_jwt_secret() -> bytes:
    secret = os.environ.get("DARCA_JWT_SECRET")
    if secret:
        return secret.encode("utf-8")
    if os.environ.get("DARCA_ENV") == "production":
        raise RuntimeError("CRITICAL: DARCA_JWT_SECRET must be set in production")
    return _DEV_JWT_SECRET.encode("utf-8")


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def hash_password(password: str) -> str:
    return generate_password_hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    if not password or not password_hash:
        return False
    return check_password_hash(password_hash, password)


# ── RFC 6238 TOTP MFA ────────────────────────────────────────────────────────
def generate_totp_secret() -> str:
    return base64.b32encode(os.urandom(20)).decode("ascii").rstrip("=")


def build_otpauth_uri(email: str, secret: str, issuer: str = "DARCA") -> str:
    return f"otpauth://totp/{issuer}:{email}?secret={secret}&issuer={issuer}&digits=6&period=30"


def _totp_at(secret: str, counter: int) -> str:
    pad = "=" * (-len(secret) % 8)
    key = base64.b32decode(secret.upper() + pad)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return f"{code % 1000000:06d}"


def verify_totp(secret: str, code: str, window: int = 1) -> bool:
    if not secret or not code:
        return False
    code_str = str(code).strip()
    now_step = int(time.time() // 30)
    for delta in range(-window, window + 1):
        if hmac.compare_digest(_totp_at(secret, now_step + delta), code_str):
            return True
    return False


# ── Sliding-Window Rate Limiter ──────────────────────────────────────────────
def rate_limit(max_requests: int = 30, window_sec: int = 60):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if os.environ.get("DARCA_DISABLE_RATE_LIMIT", "").lower() == "true":
                return fn(*args, **kwargs)
            key = f"{request.remote_addr or 'local'}:{request.endpoint or fn.__name__}"
            now = time.time()
            with _RATE_LOCK:
                bucket = _RATE_BUCKETS[key]
                while bucket and bucket[0] <= now - window_sec:
                    bucket.popleft()
                if len(bucket) >= max_requests:
                    return jsonify({
                        "error": "Rate limit exceeded. Please retry later.",
                        "retry_after_seconds": window_sec,
                    }), 429
                bucket.append(now)
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def clear_rate_limits():
    with _RATE_LOCK:
        _RATE_BUCKETS.clear()


# ── JWT & Revocation ─────────────────────────────────────────────────────────
def encode_jwt(payload: Dict[str, Any]) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(_get_jwt_secret(), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64url_encode(sig)}"


def decode_jwt(token: str, expected_type: str = "access") -> Dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed JWT")
    h_b64, p_b64, s_b64 = parts
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    expected_sig = hmac.new(_get_jwt_secret(), signing_input, hashlib.sha256).digest()
    actual_sig = _b64url_decode(s_b64)
    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Invalid JWT signature")
    payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
    if payload.get("exp", 0) < time.time():
        raise ValueError("JWT expired")
    if expected_type and payload.get("type") != expected_type:
        raise ValueError(f"Expected {expected_type} token")
    jti = payload.get("jti")
    if jti:
        conn = get_db()
        rev = conn.execute("SELECT 1 FROM revoked_tokens WHERE jti=?", (jti,)).fetchone()
        conn.close()
        if rev:
            raise ValueError("Token has been revoked")
    return payload


def revoke_token(jti: str, user_id: str = None, expires_at: float = None):
    if not jti:
        return
    conn = get_db()
    conn.execute(
        "INSERT OR IGNORE INTO revoked_tokens (jti, user_id, expires_at) VALUES (?, ?, ?)",
        (jti, user_id, expires_at or (time.time() + REFRESH_TOKEN_TTL)),
    )
    conn.commit()
    conn.close()


def issue_tokens(user: Dict[str, Any]) -> Dict[str, Any]:
    now = int(time.time())
    access_payload = {
        "jti": str(uuid.uuid4()),
        "sub": user["id"],
        "email": user.get("email"),
        "name": user["name"],
        "role": user.get("role", "CUSTODIAN"),
        "org_id": user.get("org_id", DEFAULT_ORG_ID),
        "type": "access",
        "iat": now,
        "exp": now + ACCESS_TOKEN_TTL,
    }
    refresh_payload = {
        "jti": str(uuid.uuid4()),
        "sub": user["id"],
        "type": "refresh",
        "iat": now,
        "exp": now + REFRESH_TOKEN_TTL,
    }
    return {
        "access_token": encode_jwt(access_payload),
        "refresh_token": encode_jwt(refresh_payload),
        "token_type": "Bearer",
        "expires_in": ACCESS_TOKEN_TTL,
    }


def _extract_token() -> Optional[str]:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip()
    return request.args.get("token")


def get_current_user() -> Optional[Dict[str, Any]]:
    token = _extract_token()
    if not token:
        return None
    payload = decode_jwt(token, expected_type="access")
    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE id=?", (payload["sub"],)).fetchone()
    conn.close()
    if not row:
        raise ValueError("User not found")
    user = dict(row)
    if user.get("revoked_at") is not None:
        raise PermissionError("Account/key has been revoked")
    user["_token_jti"] = payload.get("jti")
    user["_token_exp"] = payload.get("exp")
    return user


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            user = get_current_user()
        except PermissionError as e:
            log_audit_event("AUTH_DENIED", status="DENIED", details=str(e), ip_address=request.remote_addr)
            return jsonify({"error": str(e)}), 403
        except Exception as e:
            log_audit_event("AUTH_DENIED", status="DENIED", details=str(e), ip_address=request.remote_addr)
            return jsonify({"error": "Authentication required", "detail": str(e)}), 401

        if not user:
            log_audit_event("AUTH_MISSING", status="DENIED", resource_type="endpoint", resource_id=request.path, ip_address=request.remote_addr)
            return jsonify({"error": "Authentication required (Bearer token missing)"}), 401

        g.current_user = user
        return fn(*args, **kwargs)
    return wrapper


def require_role(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        @require_auth
        def wrapper(*args, **kwargs):
            user = g.current_user
            role = (user.get("role") or "").upper()
            if role not in allowed_roles:
                log_audit_event(
                    "RBAC_FORBIDDEN",
                    status="FORBIDDEN",
                    user_id=user["id"],
                    user_email=user.get("email"),
                    role=role,
                    org_id=user.get("org_id"),
                    resource_type="endpoint",
                    resource_id=request.path,
                    details=f"Role '{role}' not in allowed {allowed_roles}",
                    ip_address=request.remote_addr,
                )
                return jsonify({
                    "error": f"Forbidden: role '{role}' lacks permission for this action",
                    "required_roles": list(allowed_roles),
                }), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def check_file_access(user: Dict[str, Any], file_row: Dict[str, Any]) -> bool:
    """
    Object-level authorization:
    - Enforces organization isolation (org_id)
    - For CUSTODIAN: if file belongs to a case_id, requires case assignment or uploader ownership.
    """
    user_org = user.get("org_id") or DEFAULT_ORG_ID
    file_org = file_row.get("org_id") or DEFAULT_ORG_ID
    if user_org != file_org:
        return False

    role = (user.get("role") or "").upper()
    if role in ("ADMIN", "EXAMINER", "AUDITOR", "VIEWER"):
        return True

    case_id = file_row.get("case_id")
    if not case_id:
        return True
    if file_row.get("uploaded_by") == user["id"]:
        return True

    conn = get_db()
    assigned = conn.execute(
        "SELECT 1 FROM case_assignments WHERE case_id=? AND user_id=?",
        (case_id, user["id"]),
    ).fetchone()
    conn.close()
    return assigned is not None
