"""
DARC-X Court-Admissible Forensic Dossier & Offline Verification Bundle Generator
Resolves Limitation 7:
Produces:
1. Archival PDF/A-1b-tagged Forensic Dossier containing Case Header, Baseline Provenance
   Manifest, Chain-of-Custody Chronology, Forensic Telemetry, and Environment Fingerprints.
2. Self-Contained Verification Archive (.zip) containing original evidence, detached
   RFC 3161 .tst tokens, chain.json, and standalone `verify_offline.py`.
"""
import io
import os
import sys
import json
import time
import base64
import hashlib
import zipfile
import platform
import subprocess
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional

import pymupdf as fitz  # PyMuPDF
import cryptography

IST_TZ = timezone(timedelta(hours=5, minutes=30))


def _get_git_commit() -> str:
    try:
        repo_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=repo_dir,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
        return out.decode("utf-8").strip()
    except Exception:
        return "unavailable"


def get_environment_fingerprint() -> Dict[str, Any]:
    return {
        "system": "DARC-X / VeriTrace",
        "git_commit": _get_git_commit(),
        "python_version": platform.python_version(),
        "cryptography_version": getattr(cryptography, "__version__", "unknown"),
        "platform": platform.platform(),
        "standards": [
            "ISO/IEC 27037:2012",
            "FRE Rule 902(13)/(14)",
            "FIPS 180-4 (SHA-256)",
            "FIPS 204 (ML-DSA-65)",
            "RFC 8032 (Ed25519)",
            "RFC 3161 (TSA)",
        ],
    }


def generate_forensic_dossier_pdf(
    file_id: str,
    original_filename: str,
    original_bytes: bytes,
    records: List[Dict[str, Any]],
    actors: Dict[str, Dict[str, Any]],
    verification_result: Dict[str, Any],
    forensic_telemetry: Optional[Dict[str, Any]] = None,
    case_reference: Optional[str] = None,
) -> bytes:
    """Generates a court-admissible archival PDF Forensic Dossier."""
    now_utc = datetime.now(timezone.utc)
    now_ist = now_utc.astimezone(IST_TZ)
    sha256_hex = hashlib.sha256(original_bytes).hexdigest() if original_bytes else "N/A"
    blake2b_hex = hashlib.blake2b(original_bytes, digest_size=32).hexdigest() if original_bytes else "N/A"
    env_fp = get_environment_fingerprint()

    acquirer = "Unknown"
    if records:
        first_actor_id = records[0].get("actor_id")
        acquirer = actors.get(first_actor_id, {}).get("name", first_actor_id or "Unknown")

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)  # A4
    y = 48

    def write_line(text: str, fontsize: float = 9.5, bold: bool = False, color=(0.1, 0.12, 0.16)):
        nonlocal page, y
        if y > 785:
            page = doc.new_page(width=595, height=842)
            y = 48
        fontname = "helv" if not bold else "hebo"
        page.insert_text((44, y), text, fontsize=fontsize, fontname=fontname, color=color)
        y += fontsize * 1.45

    def write_section(title: str):
        nonlocal y
        y += 6
        write_line(title, fontsize=11.5, bold=True, color=(0.05, 0.25, 0.55))
        y += 2

    # Header
    write_line("DARC-X COURT-ADMISSIBLE FORENSIC DOSSIER", fontsize=15, bold=True, color=(0.05, 0.15, 0.35))
    write_line("Technical Authentication Record (ISO/IEC 27037 & FRE 902(13)/(14))", fontsize=9, color=(0.35, 0.4, 0.45))
    y += 6

    # 1. Case & Custody Header
    write_section("1. CASE & CUSTODY HEADER")
    write_line(f"Case Reference ID : {case_reference or f'DARCX-{file_id[:8].upper()}'}")
    write_line(f"Evidence Item ID  : {file_id}")
    write_line(f"Original Filename : {original_filename}")
    write_line(f"Acquiring Examiner: {acquirer}")
    write_line(f"Generated (UTC)   : {now_utc.strftime('%Y-%m-%dT%H:%M:%SZ')}")
    write_line(f"Generated (IST)   : {now_ist.strftime('%d %b %Y, %I:%M:%S %p IST')}")
    write_line(f"Chain Verdict     : {verification_result.get('status', 'UNKNOWN')} (Valid={verification_result.get('valid')})")

    # 2. Baseline Provenance Manifest
    write_section("2. BASELINE PROVENANCE MANIFEST")
    write_line(f"Genesis SHA-256   : {sha256_hex}")
    write_line(f"Genesis BLAKE2b   : {blake2b_hex}")
    write_line(f"Payload Size      : {len(original_bytes) if original_bytes else 0} bytes")
    fmt_name = (forensic_telemetry or {}).get("format", "UNKNOWN")
    write_line(f"Detected Format   : {fmt_name}")

    # 3. Chain-of-Custody Chronology
    write_section("3. CHAIN-OF-CUSTODY CHRONOLOGY")
    for idx, rec in enumerate(records, 1):
        actor_id = rec.get("actor_id", "")
        actor_info = actors.get(actor_id, {})
        actor_name = actor_info.get("name", actor_id)
        pub_fp = hashlib.sha256(str(actor_info.get("public_key", "")).encode("utf-8")).hexdigest()[:16]
        ts_utc = datetime.fromtimestamp(rec.get("timestamp", 0), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        tsa_status = "TSA-CERTIFIED" if (rec.get("tsa_certified_utc") or (rec.get("metadata") or {}).get("rfc3161", {}).get("success")) else "LOCAL-CLOCK"
        write_line(
            f"Hop #{idx} [{rec.get('action_type')}] | Actor: {actor_name} (PK:{pub_fp}) | {ts_utc} | {tsa_status}",
            fontsize=8.5,
            bold=True,
        )
        write_line(
            f"   RecordHash: {rec.get('record_hash', '')[:32]}...  ContentHash: {rec.get('file_content_hash', '')[:32]}...",
            fontsize=8.0,
        )
        iso = (rec.get("metadata") or {}).get("iso_27037") if isinstance(rec.get("metadata"), dict) else None
        if isinstance(iso, dict):
            write_line(
                f"   ISO/IEC 27037: Badge={iso.get('investigator_badge') or 'N/A'} | "
                f"Location={iso.get('custody_location') or 'N/A'} | "
                f"Tool={iso.get('acquisition_tool') or 'N/A'}",
                fontsize=8.0,
            )

    # 4. Forensic Examination Telemetry
    write_section("4. FORENSIC EXAMINATION TELEMETRY")
    if forensic_telemetry:
        write_line(f"Dispatcher Route  : {forensic_telemetry.get('dispatcher_route', 'N/A')}")
        write_line(f"Summary           : {str(forensic_telemetry.get('summary', 'N/A'))[:95]}")
        if forensic_telemetry.get("lsb_summary"):
            write_line(f"LSB Steganography : {str(forensic_telemetry.get('lsb_summary'))[:95]}")
        cal = forensic_telemetry.get("calibrated_assessment")
        if isinstance(cal, dict):
            bm = cal.get("benchmark_metrics", {})
            write_line(
                f"Calibrated P(Tampered|x): {cal.get('calibrated_tamper_probability')} "
                f"({cal.get('confidence_tier')}) | Benchmark FPR={bm.get('false_positive_rate')}, F1={bm.get('f1_score')}",
                fontsize=8.5,
            )
    else:
        write_line("No additional media telemetry attached.")

    # 5. Software & Environment Fingerprints
    write_section("5. SOFTWARE & ENVIRONMENT FINGERPRINTS")
    write_line(f"System / Commit   : {env_fp['system']} (git: {env_fp['git_commit']})")
    write_line(f"Runtime           : Python {env_fp['python_version']} | cryptography {env_fp['cryptography_version']}")
    write_line(f"Standards         : {', '.join(env_fp['standards'])}")

    # Embed PDF/A-1b metadata & XMP packet
    doc.set_metadata({
        "title": f"DARC-X Forensic Dossier - {original_filename}",
        "author": f"DARC-X Examiner ({acquirer})",
        "subject": f"Chain-of-Custody Forensic Dossier for {file_id}",
        "keywords": "DARC-X, VeriTrace, ISO 27037, FRE 902, PDF/A-1b, Forensic Dossier",
        "creator": "DARC-X Forensic Dossier Generator v1.0",
    })
    xmp_packet = (
        '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about="" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/">'
        '<pdfaid:part>1</pdfaid:part><pdfaid:conformance>B</pdfaid:conformance>'
        '</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?>'
    )
    try:
        doc.set_xml_metadata(xmp_packet)
    except Exception:
        pass

    pdf_bytes = doc.tobytes(deflate=True)
    doc.close()
    return pdf_bytes


OFFLINE_VERIFY_SCRIPT = '''#!/usr/bin/env python3
"""
DARC-X Standalone Offline Verification Script (verify_offline.py)
Requires ONLY Python 3 standard library to verify hash-chain, canonical record hashes,
transfer invariance, and key revocation timestamps independently of the DARC-X server.
If `cryptography` is installed, also verifies Ed25519 / ML-DSA-65 digital signatures.
"""
import hashlib
import json
import os
import sys


def canonical_bytes(record: dict) -> bytes:
    signable = {}
    for k, v in record.items():
        if k in (
            "record_hash", "signature", "mldsa_signature", "algo", "rfc3161",
            "tsa_certified_utc", "tsa_certified_ist", "tsa_cert_info",
            "tsa_serial", "tsa_policy", "tsa_verified",
        ):
            continue
        if k == "metadata" and isinstance(v, dict):
            v = {mk: mv for mk, mv in v.items() if mk not in ("rfc3161", "_mldsa_signature")}
        signable[k] = v
    return json.dumps(signable, sort_keys=True).encode("utf-8")


def verify_bundle(base_dir: str) -> dict:
    chain_path = os.path.join(base_dir, "chain.json")
    with open(chain_path, "r", encoding="utf-8") as f:
        bundle = json.load(f)

    records = bundle["records"]
    actors = bundle["actors"]
    orig_rel = bundle["original_evidence_path"]
    orig_path = os.path.join(base_dir, orig_rel)

    with open(orig_path, "rb") as f:
        orig_sha256 = hashlib.sha256(f.read()).hexdigest()

    if not records:
        return {"status": "FAIL", "error_code": "EMPTY_LEDGER", "message": "Empty ledger in chain.json"}

    if orig_sha256 != records[0]["file_content_hash"]:
        return {"status": "FAIL", "error_code": "EVIDENCE_DIGEST_MISMATCH", "message": f"Genesis evidence hash mismatch: {orig_sha256} != {records[0]['file_content_hash']}"}

    can_verify_sig = False
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from cryptography.hazmat.primitives.asymmetric import mldsa
        can_verify_sig = True
    except ImportError:
        pass

    prev_hash = None
    expected_file_id = records[0].get("file_id")
    for idx, rec in enumerate(records):
        if expected_file_id is not None and rec.get("file_id") != expected_file_id:
            return {"status": "FAIL", "error_code": "CONTEXT_REPLAY_MISMATCH", "message": f"Hop {idx}: file_id mismatch"}
        if rec.get("prev_record_hash") != prev_hash:
            return {"status": "FAIL", "error_code": "CHAIN_DISCONTINUITY", "message": f"Hop {idx}: prev_record_hash mismatch"}

        signable = canonical_bytes(rec)
        calc_hash = hashlib.sha256(signable).hexdigest()
        if calc_hash != rec.get("record_hash"):
            return {"status": "FAIL", "error_code": "RECORD_HASH_MISMATCH", "message": f"Hop {idx}: canonical record_hash mismatch"}

        actor = actors.get(rec["actor_id"], {})
        revoked_at = actor.get("revoked_at")
        if revoked_at is not None and rec["timestamp"] > revoked_at:
            return {"status": "FAIL", "error_code": "KEY_REVOKED", "message": f"Hop {idx}: signed after actor key revocation"}

        if rec.get("action_type") == "TRANSFER" and idx > 0:
            if rec["file_content_hash"] != records[idx - 1]["file_content_hash"]:
                return {"status": "FAIL", "error_code": "TRANSFER_DIGEST_MISMATCH", "message": f"Hop {idx}: TRANSFER altered file_content_hash"}

        if can_verify_sig and actor.get("public_key"):
            pub_raw = actor["public_key"]
            for rot in bundle.get("key_rotations", []):
                if rot.get("user_id") == rec["actor_id"] and rec["timestamp"] <= rot.get("rotated_at", 0):
                    pub_raw = rot["old_public_key"]
                    break
            try:
                try:
                    pub_obj = json.loads(pub_raw)
                except (json.JSONDecodeError, TypeError):
                    pub_obj = None
                if isinstance(pub_obj, dict) and "ed25519" in pub_obj:
                    if rec.get("algo") not in (None, "ed25519+mldsa65", "hybrid"):
                        return {"status": "FAIL", "error_code": "ALGO_DOWNGRADE_DETECTED", "message": f"Hop {idx}: unexpected algo '{rec.get('algo')}' for hybrid key"}
                    if not rec.get("signature") or not rec.get("mldsa_signature"):
                        return {"status": "FAIL", "error_code": "SIGNATURE_STRIPPED", "message": f"Hop {idx}: missing Ed25519 or ML-DSA-65 signature component"}
                    Ed25519PublicKey.from_public_bytes(bytes.fromhex(pub_obj["ed25519"])).verify(
                        bytes.fromhex(rec["signature"]), signable
                    )
                    ml_info = json.loads(pub_obj["mldsa65"])
                    mldsa.MLDSA65PublicKey.from_public_bytes(bytes.fromhex(ml_info["key"])).verify(
                        bytes.fromhex(rec["mldsa_signature"]), signable
                    )
                elif isinstance(pub_obj, dict) and pub_obj.get("algo") == "mldsa65":
                    mldsa.MLDSA65PublicKey.from_public_bytes(bytes.fromhex(pub_obj["key"])).verify(
                        bytes.fromhex(rec["signature"]), signable
                    )
                else:
                    Ed25519PublicKey.from_public_bytes(bytes.fromhex(pub_raw)).verify(
                        bytes.fromhex(rec["signature"]), signable
                    )
            except Exception as exc:
                return {"status": "FAIL", "error_code": "SIGNATURE_INVALID", "message": f"Hop {idx}: signature verification failed ({type(exc).__name__})"}

        prev_hash = rec["record_hash"]

    return {"status": "PASS", "error_code": "VALID", "hops_verified": len(records), "genesis_sha256": orig_sha256, "signatures_checked": can_verify_sig}


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    as_json = "--json" in sys.argv
    res = verify_bundle(base_dir)
    if as_json:
        print(json.dumps(res))
        sys.exit(0 if res["status"] == "PASS" else 1)
    if res["status"] != "PASS":
        print(f"[FAIL] ({res['error_code']}) {res['message']}")
        sys.exit(1)
    print(f"[OK] Genesis evidence SHA-256 verified: {res['genesis_sha256']}")
    if not res["signatures_checked"]:
        print("[INFO] `cryptography` package not installed; verifying SHA-256 hash-chain & invariants only.")
    print(f"[PASS] Verified all {res['hops_verified']} custody hop(s) offline.")


if __name__ == "__main__":
    main()
'''


def generate_verification_bundle_zip(
    file_id: str,
    original_filename: str,
    original_bytes: bytes,
    records: List[Dict[str, Any]],
    actors: Dict[str, Dict[str, Any]],
    key_rotations: Optional[List[Dict[str, Any]]] = None,
    dossier_pdf_bytes: Optional[bytes] = None,
) -> bytes:
    """Creates a self-contained .zip verification archive with evidence, .tst tokens, chain.json, and verify_offline.py."""
    buf = io.BytesIO()
    safe_name = os.path.basename(original_filename or f"{file_id}.bin")
    evidence_rel = f"evidence/{safe_name}"

    chain_manifest = {
        "bundle_version": "1.0",
        "file_id": file_id,
        "original_filename": safe_name,
        "original_evidence_path": evidence_rel,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": get_environment_fingerprint(),
        "actors": actors,
        "key_rotations": key_rotations or [],
        "records": records,
    }

    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(evidence_rel, original_bytes or b"")
        zf.writestr("chain.json", json.dumps(chain_manifest, indent=2))
        zf.writestr("verify_offline.py", OFFLINE_VERIFY_SCRIPT)
        if dossier_pdf_bytes:
            zf.writestr("forensic_dossier.pdf", dossier_pdf_bytes)

        for idx, rec in enumerate(records, 1):
            meta = rec.get("metadata") if isinstance(rec.get("metadata"), dict) else {}
            rfc = rec.get("rfc3161") or meta.get("rfc3161") or {}
            tst_b64 = rfc.get("tst_token_b64")
            if tst_b64:
                try:
                    zf.writestr(f"tsa_tokens/hop_{idx}.tst", base64.b64decode(tst_b64))
                except Exception:
                    pass

    return buf.getvalue()
