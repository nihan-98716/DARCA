"""
DARC-X Detached Checkpoint & Rollback Detection Engine
Resolves Limitations 1 & 6:
Generates detached, digitally signed Epoch Checkpoints with Merkle roots and
optional RFC 3161 TSA anchoring, and detects SQLite rollback/truncation attacks
on startup and audit.
"""
import os
import json
import hashlib
import re
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Tuple

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey, Ed25519PublicKey
)
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature

DEFAULT_CHECKPOINT_DIR = os.environ.get("DARCA_CHECKPOINT_DIR") or os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "checkpoints")
)


class RollbackAttackError(RuntimeError):
    """Raised when the SQLite ledger has fewer records than a signed checkpoint."""


class HistoricalCorruptionError(RuntimeError):
    """Raised when historical ledger hashes or Merkle root diverge from a signed checkpoint."""


class CheckpointIntegrityError(RuntimeError):
    """Raised when a detached checkpoint's own cryptographic signature is invalid."""


def canonical_json_bytes(obj: dict) -> bytes:
    """RFC 8785-style deterministic canonical JSON serialization."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def compute_merkle_root(record_hashes: List[str]) -> str:
    """Computes a binary SHA-256 Merkle root over an ordered list of record hashes."""
    if not record_hashes:
        return hashlib.sha256(b"EMPTY_LEDGER").hexdigest()

    sha256 = hashlib.sha256
    level = [h.encode("utf-8") for h in record_hashes]
    while len(level) > 1:
        next_level = []
        n = len(level)
        for i in range(0, n, 2):
            left = level[i]
            right = level[i + 1] if i + 1 < n else left
            next_level.append(sha256(left + b"|" + right).hexdigest().encode("utf-8"))
        level = next_level
    return level[0].decode("utf-8")


def compute_state_digest(
    epoch: int,
    record_count: int,
    latest_record_hash: str,
    merkle_root: str,
    timestamp_utc: str,
) -> str:
    """
    Mathematical Checkpoint Specification:
    StateDigest_k = SHA-256(k || C_k || H_latest || M_merkle || T_k)
    """
    payload = f"{epoch}|{record_count}|{latest_record_hash}|{merkle_root}|{timestamp_utc}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _ensure_audit_authority_keys(checkpoint_dir: str) -> Tuple[Ed25519PrivateKey, Ed25519PublicKey]:
    """
    Loads or initializes the independent Audit Authority Ed25519 keypair
    stored outside the SQLite database in `checkpoint_dir`.
    """
    os.makedirs(checkpoint_dir, exist_ok=True)
    priv_path = os.path.join(checkpoint_dir, "audit_authority.key")
    pub_path = os.path.join(checkpoint_dir, "audit_authority.pub")

    if os.path.exists(priv_path) and os.path.exists(pub_path):
        with open(priv_path, "rb") as f:
            priv = serialization.load_pem_private_key(f.read(), password=None)
        with open(pub_path, "r", encoding="utf-8") as f:
            pub = Ed25519PublicKey.from_public_bytes(bytes.fromhex(f.read().strip()))
        return priv, pub

    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key()

    priv_pem = priv.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub_hex = pub.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    ).hex()

    with open(priv_path, "wb") as f:
        f.write(priv_pem)
    with open(pub_path, "w", encoding="utf-8") as f:
        f.write(pub_hex)

    return priv, pub


def _ensure_audit_authority_mldsa_keys(checkpoint_dir: str):
    """Loads or initializes the independent Audit Authority ML-DSA-65 (FIPS 204) keypair."""
    from cryptography.hazmat.primitives.asymmetric import mldsa
    os.makedirs(checkpoint_dir, exist_ok=True)
    priv_path = os.path.join(checkpoint_dir, "audit_authority_mldsa.key")
    pub_path = os.path.join(checkpoint_dir, "audit_authority_mldsa.pub")

    if os.path.exists(priv_path) and os.path.exists(pub_path):
        with open(priv_path, "r", encoding="utf-8") as f:
            priv = mldsa.MLDSA65PrivateKey.from_seed_bytes(bytes.fromhex(f.read().strip()))
        with open(pub_path, "r", encoding="utf-8") as f:
            pub = mldsa.MLDSA65PublicKey.from_public_bytes(bytes.fromhex(f.read().strip()))
        return priv, pub

    # Attempt restore from AWS SSM Parameter Store (Standard Tier) if configured
    ssm_param = os.environ.get("DARCA_CHECKPOINT_SSM_PARAM", "").strip()
    if ssm_param:
        try:
            import boto3
            ssm = boto3.client("ssm", region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
            resp = ssm.get_parameter(Name=ssm_param, WithDecryption=True)
            blob = json.loads(resp["Parameter"]["Value"])
            with open(priv_path, "w", encoding="utf-8") as f:
                f.write(blob["seed_hex"])
            with open(pub_path, "w", encoding="utf-8") as f:
                f.write(blob["pub_hex"])
            priv = mldsa.MLDSA65PrivateKey.from_seed_bytes(bytes.fromhex(blob["seed_hex"]))
            pub = mldsa.MLDSA65PublicKey.from_public_bytes(bytes.fromhex(blob["pub_hex"]))
            return priv, pub
        except Exception:
            pass

    priv = mldsa.MLDSA65PrivateKey.generate()
    pub = priv.public_key()
    seed_hex = priv.private_bytes(encoding=serialization.Encoding.Raw, format=serialization.PrivateFormat.Raw, encryption_algorithm=serialization.NoEncryption()).hex()
    pub_hex = pub.public_bytes(encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw).hex()
    with open(priv_path, "w", encoding="utf-8") as f:
        f.write(seed_hex)
    with open(pub_path, "w", encoding="utf-8") as f:
        f.write(pub_hex)
    if ssm_param:
        try:
            import boto3
            ssm = boto3.client("ssm", region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
            ssm.put_parameter(Name=ssm_param, Value=json.dumps({"seed_hex": seed_hex, "pub_hex": pub_hex}), Type="SecureString", Overwrite=True)
        except Exception:
            pass
    return priv, pub


def create_key_transition_manifest(
    old_priv,
    old_pub,
    new_pub,
    transition_epoch: int,
    checkpoint_dir: str = DEFAULT_CHECKPOINT_DIR,
    storage=None,
) -> Dict[str, Any]:
    """Creates and signs an authenticated ML-DSA-65 key-transition manifest."""
    old_fp = hashlib.sha256(old_pub.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).hexdigest()
    new_fp = hashlib.sha256(new_pub.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).hexdigest()
    body = {
        "manifest_type": "ML_DSA_65_KEY_TRANSITION",
        "old_pubkey_sha256": old_fp,
        "new_pubkey_sha256": new_fp,
        "transition_epoch": transition_epoch,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
    msg = canonical_json_bytes(body)
    body["transition_signature"] = old_priv.sign(msg).hex()
    fname = f"key_transition_epoch_{transition_epoch}.json"
    out_path = os.path.join(checkpoint_dir, fname)
    payload = canonical_json_bytes(body)
    with open(out_path, "wb") as f:
        f.write(payload)
    if storage is not None:
        try:
            storage.save_worm_checkpoint(fname, payload)
        except Exception:
            pass
    return body


_PUBKEY_CACHE: Dict[str, Tuple[int, int, Ed25519PublicKey]] = {}
_CHECKPOINT_CACHE: Dict[str, Tuple[int, int, Dict[str, Any]]] = {}


def _get_audit_public_key(checkpoint_dir: str) -> Optional[Ed25519PublicKey]:
    pub_path = os.path.join(checkpoint_dir, "audit_authority.pub")
    try:
        st = os.stat(pub_path)
    except OSError:
        return None
    cached = _PUBKEY_CACHE.get(pub_path)
    if cached and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
        return cached[2]
    with open(pub_path, "r", encoding="utf-8") as f:
        pub = Ed25519PublicKey.from_public_bytes(bytes.fromhex(f.read().strip()))
    _PUBKEY_CACHE[pub_path] = (st.st_mtime_ns, st.st_size, pub)
    return pub


def _list_checkpoint_files(checkpoint_dir: str) -> List[Tuple[int, str]]:
    if not os.path.exists(checkpoint_dir):
        return []
    found = []
    for fname in os.listdir(checkpoint_dir):
        m = re.match(r"^checkpoint_epoch_(\d+)\.json$", fname)
        if m:
            found.append((int(m.group(1)), os.path.join(checkpoint_dir, fname)))
    found.sort(key=lambda x: x[0])
    return found


def _sign_digest_with_kms_or_local(state_digest: str, checkpoint_dir: str) -> Tuple[str, str]:
    """
    Signs state_digest using AWS KMS asymmetric key if DARCA_CHECKPOINT_KMS_KEY_ID is set,
    otherwise signs with the independent local Ed25519 Audit Authority key.
    Returns (signature_hex, signer_mode).
    """
    kms_key_id = os.environ.get("DARCA_CHECKPOINT_KMS_KEY_ID", "").strip()
    if kms_key_id:
        import boto3
        kms = boto3.client("kms")
        resp = kms.sign(
            KeyId=kms_key_id,
            Message=state_digest.encode("utf-8"),
            MessageType="RAW",
            SigningAlgorithm=os.environ.get("DARCA_CHECKPOINT_KMS_ALG", "ECDSA_SHA_256"),
        )
        return resp["Signature"].hex(), f"aws-kms:{kms_key_id}"

    priv, _ = _ensure_audit_authority_keys(checkpoint_dir)
    return priv.sign(state_digest.encode("utf-8")).hex(), "ed25519-local"


def create_checkpoint(
    records: List[Dict[str, Any]],
    checkpoint_dir: str = DEFAULT_CHECKPOINT_DIR,
    audit_signer_id: str = "auditor-witness-01",
    request_tsa: bool = False,
    storage=None,
) -> Dict[str, Any]:
    """
    Creates and persists a detached, digitally signed Epoch Checkpoint.
    `records` must be ordered oldest -> newest.
    Optionally mirrors checkpoint to cloud WORM storage (`storage.save_worm_checkpoint`).
    """
    _ensure_audit_authority_keys(checkpoint_dir)
    existing = _list_checkpoint_files(checkpoint_dir)
    next_epoch = (existing[-1][0] + 1) if existing else 1

    record_count = len(records)
    record_hashes = [r["record_hash"] for r in records]
    latest_record_hash = record_hashes[-1] if record_hashes else "GENESIS_EMPTY"
    merkle_root = compute_merkle_root(record_hashes)
    timestamp_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    state_digest = compute_state_digest(
        next_epoch, record_count, latest_record_hash, merkle_root, timestamp_utc
    )
    signature_hex, signer_mode = _sign_digest_with_kms_or_local(state_digest, checkpoint_dir)

    rfc3161_token_b64 = None
    if request_tsa:
        try:
            from tsa_client import request_timestamp_token
            sig_hash = hashlib.sha256(signature_hex.encode("utf-8")).hexdigest()
            tsa_res = request_timestamp_token(sig_hash, timeout=2.5)
            if tsa_res.get("success"):
                rfc3161_token_b64 = tsa_res.get("tst_token_b64")
        except Exception:
            pass

    ml_priv, ml_pub = _ensure_audit_authority_mldsa_keys(checkpoint_dir)
    ml_pub_sha256 = hashlib.sha256(
        ml_pub.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    ).hexdigest() if hasattr(ml_pub, "public_bytes") else ""
    checkpoint = {
        "checkpoint_version": "1.0",
        "epoch": next_epoch,
        "record_count": record_count,
        "latest_record_hash": latest_record_hash,
        "merkle_root": merkle_root,
        "timestamp_utc": timestamp_utc,
        "state_digest": state_digest,
        "audit_signer_id": audit_signer_id,
        "signer_mode": signer_mode,
        "signature": signature_hex,
        "mldsa_signature": ml_priv.sign(state_digest.encode("utf-8")).hex(),
        "authority_pubkey_sha256": ml_pub_sha256,
        "rfc3161_token_b64": rfc3161_token_b64,
    }

    for _ in range(10):
        fname = f"checkpoint_epoch_{next_epoch}.json"
        out_path = os.path.join(checkpoint_dir, fname)
        try:
            payload_bytes = canonical_json_bytes(checkpoint)
            with open(out_path, "xb") as f:
                f.write(payload_bytes)
            try:
                st = os.stat(out_path)
                _CHECKPOINT_CACHE[out_path] = (st.st_mtime_ns, st.st_size, checkpoint)
            except OSError:
                pass
            if storage is not None:
                try:
                    storage.save_worm_checkpoint(fname, payload_bytes)
                except Exception:
                    pass
            break
        except FileExistsError:
            next_epoch += 1
            checkpoint["epoch"] = next_epoch
            state_digest = compute_state_digest(
                next_epoch, record_count, latest_record_hash, merkle_root, timestamp_utc
            )
            checkpoint["state_digest"] = state_digest
            checkpoint["signature"], checkpoint["signer_mode"] = _sign_digest_with_kms_or_local(
                state_digest, checkpoint_dir
            )
            ml_priv, _ = _ensure_audit_authority_mldsa_keys(checkpoint_dir)
            checkpoint["mldsa_signature"] = ml_priv.sign(state_digest.encode("utf-8")).hex()

    return checkpoint


def load_latest_checkpoint(checkpoint_dir: str = DEFAULT_CHECKPOINT_DIR) -> Optional[Dict[str, Any]]:
    files = _list_checkpoint_files(checkpoint_dir)
    if not files:
        return None
    path = files[-1][1]
    try:
        st = os.stat(path)
        cached = _CHECKPOINT_CACHE.get(path)
        if cached and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
            return cached[2]
        with open(path, "r", encoding="utf-8") as f:
            cp = json.load(f)
        _CHECKPOINT_CACHE[path] = (st.st_mtime_ns, st.st_size, cp)
        return cp
    except OSError:
        return None


def list_checkpoints(checkpoint_dir: str = DEFAULT_CHECKPOINT_DIR) -> List[Dict[str, Any]]:
    checkpoints = []
    for _, path in _list_checkpoint_files(checkpoint_dir):
        with open(path, "r", encoding="utf-8") as f:
            checkpoints.append(json.load(f))
    return checkpoints


def verify_checkpoint_signature(
    checkpoint: Dict[str, Any],
    checkpoint_dir: str = DEFAULT_CHECKPOINT_DIR,
) -> Tuple[bool, str]:
    expected_digest = compute_state_digest(
        checkpoint["epoch"],
        checkpoint["record_count"],
        checkpoint["latest_record_hash"],
        checkpoint["merkle_root"],
        checkpoint["timestamp_utc"],
    )
    if checkpoint.get("state_digest") and checkpoint["state_digest"] != expected_digest:
        return False, "Checkpoint state_digest mismatch"

    signer_mode = checkpoint.get("signer_mode", "")
    if signer_mode.startswith("aws-kms:"):
        kms_key_id = signer_mode.split(":", 1)[1].strip() or os.environ.get("DARCA_CHECKPOINT_KMS_KEY_ID", "").strip()
        if not kms_key_id:
            return False, "Missing KMS key ID for aws-kms checkpoint"
        try:
            import boto3
            kms = boto3.client("kms")
            resp = kms.verify(
                KeyId=kms_key_id,
                Message=expected_digest.encode("utf-8"),
                MessageType="RAW",
                Signature=bytes.fromhex(checkpoint["signature"]),
                SigningAlgorithm=os.environ.get("DARCA_CHECKPOINT_KMS_ALG", "ECDSA_SHA_256"),
            )
            if resp.get("SignatureValid"):
                return True, f"Valid AWS KMS signature ({kms_key_id})"
            return False, "AWS KMS signature verification returned invalid"
        except Exception as e:
            return False, f"AWS KMS checkpoint verification error: {e}"

    pub = _get_audit_public_key(checkpoint_dir)
    if pub is None:
        return False, "Audit Authority public key missing"

    try:
        pub.verify(bytes.fromhex(checkpoint["signature"]), expected_digest.encode("utf-8"))
        if checkpoint.get("mldsa_signature"):
            _, ml_pub = _ensure_audit_authority_mldsa_keys(checkpoint_dir)
            ml_pub.verify(bytes.fromhex(checkpoint["mldsa_signature"]), expected_digest.encode("utf-8"))
        return True, "Valid Hybrid (Ed25519 + ML-DSA-65) Audit Authority signature"
    except (InvalidSignature, ValueError, KeyError) as e:
        return False, f"Invalid checkpoint signature: {e}"


def verify_ledger_against_checkpoints(
    db_records: List[Dict[str, Any]],
    checkpoint_dir: str = DEFAULT_CHECKPOINT_DIR,
    raise_on_error: bool = True,
) -> Dict[str, Any]:
    """
    Verifies the SQLite ledger against the latest detached signed checkpoint.
    - DB Count < Checkpoint Count => ROLLBACK ATTACK DETECTED
    - DB Hash/Merkle at Checkpoint Count != Checkpoint => HISTORICAL RECORD CORRUPTION
    - DB Count >= Checkpoint Count and prefix matches => LEDGER VERIFIED & CONSISTENT
    """
    latest_cp = load_latest_checkpoint(checkpoint_dir)
    if latest_cp is None:
        return {
            "valid": True,
            "checked": False,
            "status": "NO_CHECKPOINTS",
            "message": "No detached checkpoints found yet; ledger baseline unanchored.",
            "db_count": len(db_records),
        }

    sig_ok, sig_msg = verify_checkpoint_signature(latest_cp, checkpoint_dir)
    if not sig_ok:
        msg = f"CHECKPOINT INTEGRITY FAILURE at epoch {latest_cp.get('epoch')}: {sig_msg}"
        if raise_on_error:
            raise CheckpointIntegrityError(msg)
        return {"valid": False, "checked": True, "status": "CHECKPOINT_SIGNATURE_INVALID", "message": msg}

    cp_count = int(latest_cp["record_count"])
    db_count = len(db_records)

    if db_count < cp_count:
        msg = (
            f"ROLLBACK ATTACK DETECTED: Database has {db_count} record(s), "
            f"but signed Epoch {latest_cp['epoch']} checkpoint requires at least {cp_count} record(s)."
        )
        if raise_on_error:
            raise RollbackAttackError(msg)
        return {
            "valid": False,
            "checked": True,
            "status": "ROLLBACK_ATTACK_DETECTED",
            "message": msg,
            "epoch": latest_cp["epoch"],
            "checkpoint_count": cp_count,
            "db_count": db_count,
        }

    if cp_count > 0:
        prefix_hashes = [r["record_hash"] for r in db_records[:cp_count]]
        db_hash_at_c = prefix_hashes[-1]
        db_merkle_at_c = compute_merkle_root(prefix_hashes)

        if db_hash_at_c != latest_cp["latest_record_hash"] or db_merkle_at_c != latest_cp["merkle_root"]:
            msg = (
                f"HISTORICAL RECORD CORRUPTION: Ledger state at record #{cp_count} "
                f"diverges from signed Epoch {latest_cp['epoch']} checkpoint."
            )
            if raise_on_error:
                raise HistoricalCorruptionError(msg)
            return {
                "valid": False,
                "checked": True,
                "status": "HISTORICAL_RECORD_CORRUPTION",
                "message": msg,
                "epoch": latest_cp["epoch"],
                "checkpoint_count": cp_count,
                "db_count": db_count,
            }

    return {
        "valid": True,
        "checked": True,
        "status": "LEDGER_VERIFIED_CONSISTENT",
        "message": f"Ledger verified consistent with Epoch {latest_cp['epoch']} ({cp_count} anchored records, {db_count} current records).",
        "epoch": latest_cp["epoch"],
        "checkpoint_count": cp_count,
        "db_count": db_count,
    }


def clear_checkpoints(checkpoint_dir: str = DEFAULT_CHECKPOINT_DIR) -> None:
    """Clears detached checkpoint files (used only by explicit /api/reset)."""
    if not os.path.exists(checkpoint_dir):
        return
    for fname in os.listdir(checkpoint_dir):
        if fname.startswith("checkpoint_epoch_") and fname.endswith(".json"):
            try:
                os.remove(os.path.join(checkpoint_dir, fname))
            except OSError:
                pass
