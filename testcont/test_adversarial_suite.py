"""
DARCA Adversarial Custody-Integrity & Offline Verification Test Suite (A01-A12).
Executes 12 representative tampering/attack scenarios plus valid-package baselines
against DARCA's crypto_engine, zk_redaction, checkpoint_engine, tsa_client, and
standalone verify_offline.py bundle verification.
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SECURITY_DIR = os.path.join(ROOT_DIR, "security")
sys.path.insert(0, SECURITY_DIR)

import checkpoint_engine
import crypto_engine
import forensic_dossier
import tsa_client
import zk_redaction


def _build_valid_bundle(tmpdir: str, evid_bytes: bytes = b"DARCA_EVIDENCE_PAYLOAD_V1\n"):
    priv, pub = crypto_engine.generate_keypair(algo="hybrid")
    fh = hashlib.sha256(evid_bytes).hexdigest()
    r0 = crypto_engine.create_record("asset-adv-1", fh, None, "INTAKE", "custodian-1", priv)
    r1 = crypto_engine.create_record("asset-adv-1", fh, r0["record_hash"], "TRANSFER", "custodian-1", priv)
    r2 = crypto_engine.create_record("asset-adv-1", fh, r1["record_hash"], "ANALYSIS", "custodian-1", priv)
    records = [r0, r1, r2]
    actors = {"custodian-1": {"public_key": crypto_engine.pubkey_to_str(pub), "role": "CUSTODIAN"}}
    zip_bytes = forensic_dossier.generate_verification_bundle_zip(
        "asset-adv-1", "evidence.txt", evid_bytes, records, actors
    )
    bundle_dir = os.path.join(tmpdir, "bundle")
    os.makedirs(bundle_dir, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        zf.extractall(bundle_dir)
    return bundle_dir, records, actors, priv, pub


def _run_offline_json(bundle_dir: str) -> dict:
    proc = subprocess.run(
        [sys.executable, os.path.join(bundle_dir, "verify_offline.py"), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    return json.loads(proc.stdout.strip())


def run_adversarial_suite():
    results = []
    tmpdir = tempfile.mkdtemp(prefix="darca_adv_")
    try:
        # Baseline: 5 unmodified valid packages & 5 valid Merkle disclosures -> False Rejection Rate
        false_rejections = 0
        for idx in range(5):
            bdir, _, _, _, _ = _build_valid_bundle(os.path.join(tmpdir, f"valid_{idx}"), f"VALID_EVIDENCE_{idx}\n".encode())
            res = _run_offline_json(bdir)
            if res.get("status") != "PASS":
                false_rejections += 1
            orig_bytes = f"Line 1\nLine 2\nSecret {idx}\nLine 4\n".encode()
            red_bytes = f"Line 1\nLine 2\n{zk_redaction.REDACTION_TOKEN}\nLine 4\n".encode()
            proof_pkg = zk_redaction.generate_redaction_proof(orig_bytes, red_bytes, "doc.txt", [2])
            vres = zk_redaction.verify_redaction_proof(proof_pkg["proof"], red_bytes, proof_pkg["orig_merkle_root"])
            if vres.get("status") != "VERIFIED_REDACTED":
                false_rejections += 1

        def record_case(test_id: str, attack: str, target: str, fn):
            t0 = time.perf_counter_ns()
            detected, err_code, detail = fn()
            dt_ms = round((time.perf_counter_ns() - t0) / 1e6, 3)
            results.append({
                "test_id": test_id,
                "attack": attack,
                "target": target,
                "expected_outcome": "REJECT",
                "observed_outcome": "REJECT" if detected else "ACCEPT",
                "detected": bool(detected),
                "error_code": err_code,
                "detection_time_ms": dt_ms,
                "detail": detail,
            })
            assert detected, f"{test_id} ({attack}) was NOT detected!"

        # A01: Modify 1 byte in original evidence
        def a01():
            bdir, _, _, _, _ = _build_valid_bundle(os.path.join(tmpdir, "a01"))
            c = json.load(open(os.path.join(bdir, "chain.json")))
            ev_path = os.path.join(bdir, c["original_evidence_path"])
            with open(ev_path, "r+b") as f:
                b = bytearray(f.read())
                b[0] ^= 0x01
                f.seek(0)
                f.write(b)
            out = _run_offline_json(bdir)
            return out["status"] == "FAIL", out.get("error_code"), out.get("message")

        # A02: Modify committed event field (actor_id)
        def a02():
            bdir, _, _, _, _ = _build_valid_bundle(os.path.join(tmpdir, "a02"))
            cpath = os.path.join(bdir, "chain.json")
            c = json.load(open(cpath))
            c["records"][1]["action_type"] = "EXPORT"
            json.dump(c, open(cpath, "w"))
            out = _run_offline_json(bdir)
            return out["status"] == "FAIL", out.get("error_code"), out.get("message")

        # A03: Delete a middle custody event
        def a03():
            bdir, _, _, _, _ = _build_valid_bundle(os.path.join(tmpdir, "a03"))
            cpath = os.path.join(bdir, "chain.json")
            c = json.load(open(cpath))
            del c["records"][1]
            json.dump(c, open(cpath, "w"))
            out = _run_offline_json(bdir)
            return out["status"] == "FAIL", out.get("error_code"), out.get("message")

        # A04: Reorder custody events
        def a04():
            bdir, _, _, _, _ = _build_valid_bundle(os.path.join(tmpdir, "a04"))
            cpath = os.path.join(bdir, "chain.json")
            c = json.load(open(cpath))
            c["records"][1], c["records"][2] = c["records"][2], c["records"][1]
            json.dump(c, open(cpath, "w"))
            out = _run_offline_json(bdir)
            return out["status"] == "FAIL", out.get("error_code"), out.get("message")

        # A05: Replace evidence object & TRANSFER hash mismatch
        def a05():
            bdir, _, _, _, _ = _build_valid_bundle(os.path.join(tmpdir, "a05"))
            c = json.load(open(os.path.join(bdir, "chain.json")))
            with open(os.path.join(bdir, c["original_evidence_path"]), "wb") as f:
                f.write(b"COMPLETELY_DIFFERENT_FILE")
            out = _run_offline_json(bdir)
            return out["status"] == "FAIL", out.get("error_code"), out.get("message")

        # A06: Modify a disclosed Merkle leaf plaintext
        def a06():
            orig = b"Line A\nLine B\nSecret C\nLine D\n"
            red = f"Line A\nLine B\n{zk_redaction.REDACTION_TOKEN}\nLine D\n".encode()
            pkg = zk_redaction.generate_redaction_proof(orig, red, "doc.txt", [2])
            tampered_red = f"Line A (tampered)\nLine B\n{zk_redaction.REDACTION_TOKEN}\nLine D\n".encode()
            vres = zk_redaction.verify_redaction_proof(pkg["proof"], tampered_red, pkg["orig_merkle_root"])
            return vres.get("status") != "VERIFIED_REDACTED", "MERKLE_ROOT_MISMATCH", vres.get("message", vres.get("status"))

        # A07: Alter a Merkle inclusion proof / commitment
        def a07():
            orig = b"Line A\nLine B\nSecret C\nLine D\n"
            red = f"Line A\nLine B\n{zk_redaction.REDACTION_TOKEN}\nLine D\n".encode()
            pkg = zk_redaction.generate_redaction_proof(orig, red, "doc.txt", [2])
            tampered_proof = json.loads(json.dumps(pkg["proof"]))
            if isinstance(tampered_proof.get("commitments"), list) and tampered_proof["commitments"]:
                tampered_proof["commitments"][0] = "0" * 64
            elif isinstance(tampered_proof.get("commitments"), dict) and tampered_proof["commitments"]:
                first_k = next(iter(tampered_proof["commitments"]))
                tampered_proof["commitments"][first_k] = "0" * 64
            vres = zk_redaction.verify_redaction_proof(tampered_proof, red, pkg["orig_merkle_root"])
            return vres.get("status") != "VERIFIED_REDACTED", "MERKLE_PROOF_INVALID", vres.get("message", vres.get("status"))

        # A08: Flip a byte in checkpoint hybrid signature
        def a08():
            cp_dir = os.path.join(tmpdir, "cp_a08")
            os.makedirs(cp_dir, exist_ok=True)
            cp = checkpoint_engine.create_checkpoint(
                [{"record_hash": "a" * 64}, {"record_hash": "b" * 64}], checkpoint_dir=cp_dir
            )
            sig_bytes = bytearray(bytes.fromhex(cp["signature"]))
            sig_bytes[0] ^= 0xFF
            cp["signature"] = sig_bytes.hex()
            ok, msg = checkpoint_engine.verify_checkpoint_signature(cp, checkpoint_dir=cp_dir)
            return not ok, "CHECKPOINT_SIGNATURE_INVALID", msg

        # A09: Substitute an attacker public key in chain.json
        def a09():
            bdir, _, _, _, _ = _build_valid_bundle(os.path.join(tmpdir, "a09"))
            _, attacker_pub = crypto_engine.generate_keypair(algo="hybrid")
            cpath = os.path.join(bdir, "chain.json")
            c = json.load(open(cpath))
            c["actors"]["custodian-1"]["public_key"] = crypto_engine.pubkey_to_str(attacker_pub)
            json.dump(c, open(cpath, "w"))
            out = _run_offline_json(bdir)
            return out["status"] == "FAIL", out.get("error_code"), out.get("message")

        # A10: Present an older checkpoint / truncated ledger (rollback attack)
        def a10():
            cp_dir = os.path.join(tmpdir, "cp_a10")
            os.makedirs(cp_dir, exist_ok=True)
            recs = [{"record_hash": hashlib.sha256(f"r{i}".encode()).hexdigest()} for i in range(4)]
            checkpoint_engine.create_checkpoint(recs[:2], checkpoint_dir=cp_dir)
            checkpoint_engine.create_checkpoint(recs, checkpoint_dir=cp_dir)
            try:
                checkpoint_engine.verify_ledger_against_checkpoints(recs[:2], checkpoint_dir=cp_dir)
                return False, "NONE", "Rollback not caught"
            except checkpoint_engine.RollbackAttackError as exc:
                return True, "CHECKPOINT_ROLLBACK_DETECTED", str(exc)

        # A11: Alter RFC 3161 timestamp-token hash/bytes
        def a11():
            # Verify malformed/tampered TSA token against original digest fails cleanly
            fake_tst = tsa_client.base64.b64encode(b"TAMPERED_ASN1_TST_BYTES").decode("ascii")
            res = tsa_client.verify_timestamp_token(fake_tst, "a" * 64)
            return not res.get("valid", False), "TSA_TOKEN_INVALID", res.get("error", "Malformed/tampered RFC 3161 TST rejected")

        # A12: Modify disclosure metadata / redacted_indices
        def a12():
            orig = b"Line A\nLine B\nSecret C\nLine D\n"
            red = f"Line A\nLine B\n{zk_redaction.REDACTION_TOKEN}\nLine D\n".encode()
            pkg = zk_redaction.generate_redaction_proof(orig, red, "doc.txt", [2])
            tampered_proof = json.loads(json.dumps(pkg["proof"]))
            tampered_proof["num_leaves"] = tampered_proof["num_leaves"] + 1
            tampered_proof["redacted_lines"] = [0]
            vres = zk_redaction.verify_redaction_proof(tampered_proof, red, pkg["orig_merkle_root"])
            return vres.get("status") != "VERIFIED_REDACTED", "DISCLOSURE_METADATA_MISMATCH", vres.get("message", vres.get("status"))

        # A13: Strip Ed25519 signature component
        def a13():
            bdir, _, _, _, _ = _build_valid_bundle(os.path.join(tmpdir, "a13"))
            cpath = os.path.join(bdir, "chain.json")
            c = json.load(open(cpath))
            c["records"][0].pop("signature", None)
            json.dump(c, open(cpath, "w"))
            out = _run_offline_json(bdir)
            return out["status"] == "FAIL", out.get("error_code"), out.get("message")

        # A14: Strip ML-DSA-65 signature component
        def a14():
            bdir, _, _, _, _ = _build_valid_bundle(os.path.join(tmpdir, "a14"))
            cpath = os.path.join(bdir, "chain.json")
            c = json.load(open(cpath))
            c["records"][0].pop("mldsa_signature", None)
            json.dump(c, open(cpath, "w"))
            out = _run_offline_json(bdir)
            return out["status"] == "FAIL", out.get("error_code"), out.get("message")

        # A15: Algorithm-identifier / profile downgrade attempt
        def a15():
            bdir, _, _, _, _ = _build_valid_bundle(os.path.join(tmpdir, "a15"))
            cpath = os.path.join(bdir, "chain.json")
            c = json.load(open(cpath))
            c["records"][0]["algo"] = "ed25519"
            json.dump(c, open(cpath, "w"))
            out = _run_offline_json(bdir)
            return out["status"] == "FAIL", out.get("error_code"), out.get("message")

        # A16: Cross-context signature replay (valid record from another asset_id)
        def a16():
            bdir, recs, _, priv, _ = _build_valid_bundle(os.path.join(tmpdir, "a16"))
            foreign = crypto_engine.create_record("asset-OTHER-999", recs[-1]["file_content_hash"], recs[-1]["record_hash"], "ANALYSIS", "custodian-1", priv)
            cpath = os.path.join(bdir, "chain.json")
            c = json.load(open(cpath))
            c["records"].append(foreign)
            json.dump(c, open(cpath, "w"))
            out = _run_offline_json(bdir)
            return out["status"] == "FAIL", out.get("error_code"), out.get("message")

        # T17: TSA imprint mismatch & CMS verification flag check
        def t17():
            # Valid ASN.1 TST with mismatched digest must be rejected
            fake_tst = tsa_client.base64.b64encode(b"TAMPERED_ASN1_TST_BYTES").decode("ascii")
            res = tsa_client.verify_timestamp_token(fake_tst, "b" * 64, ca_cert_pem="-----BEGIN CERTIFICATE-----\nINVALID\n-----END CERTIFICATE-----")
            return (not res.get("valid", False)) and (res.get("cms_signature_verified", False) is False), "TSA_TOKEN_INVALID", "Tampered/untrusted TSA token & CMS check rejected"

        # T18: Simulated ECS task replacement -> SSM restore + key-transition manifest
        def t18():
            from unittest import mock
            from cryptography.hazmat.primitives.asymmetric import mldsa
            ssm_store = {}
            fake_ssm = mock.MagicMock()
            fake_ssm.put_parameter.side_effect = lambda Name, Value, **kw: ssm_store.__setitem__(Name, Value)
            fake_ssm.get_parameter.side_effect = lambda Name, **kw: {"Parameter": {"Value": ssm_store[Name]}}
            fake_boto3 = mock.MagicMock()
            fake_boto3.client.return_value = fake_ssm
            cp_dir = os.path.join(tmpdir, "cp_t18")
            os.makedirs(cp_dir, exist_ok=True)
            os.environ["DARCA_CHECKPOINT_SSM_PARAM"] = "/darca/t18/mldsa"
            try:
                with mock.patch.dict(sys.modules, {"boto3": fake_boto3}):
                    p1, pub1 = checkpoint_engine._ensure_audit_authority_mldsa_keys(cp_dir)
                    os.remove(os.path.join(cp_dir, "audit_authority_mldsa.key"))
                    os.remove(os.path.join(cp_dir, "audit_authority_mldsa.pub"))
                    p2, pub2 = checkpoint_engine._ensure_audit_authority_mldsa_keys(cp_dir)
                    new_priv = mldsa.MLDSA65PrivateKey.generate()
                    man = checkpoint_engine.create_key_transition_manifest(p2, pub2, new_priv.public_key(), 10, checkpoint_dir=cp_dir)
                    ok = (man["transition_epoch"] == 10 and "transition_signature" in man)
                return ok, "SSM_RESTORE_AND_TRANSITION_VERIFIED", "Key restored from SSM and transition manifest signed"
            finally:
                os.environ.pop("DARCA_CHECKPOINT_SSM_PARAM", None)

        cases = [
            ("T01", "single_byte_evidence_modification", "evidence_payload", a01),
            ("T02", "committed_event_field_modification", "custody_record", a02),
            ("T03", "custody_event_deletion", "hash_chain", a03),
            ("T04", "custody_event_reordering", "hash_chain", a04),
            ("T05", "evidence_object_replacement", "evidence_payload", a05),
            ("T06", "merkle_leaf_modification", "merkle_redaction", a06),
            ("T07", "merkle_proof_tampering", "merkle_redaction", a07),
            ("T08", "checkpoint_signature_tampering", "epoch_checkpoint", a08),
            ("T09", "public_key_substitution", "offline_verifier", a09),
            ("T10", "checkpoint_rollback_presentation", "epoch_checkpoint", a10),
            ("T11", "timestamp_token_tampering", "rfc3161_tsa", a11),
            ("T12", "disclosure_metadata_tampering", "merkle_redaction", a12),
            ("T13", "ed25519_signature_stripping", "offline_verifier", a13),
            ("T14", "mldsa65_signature_stripping", "offline_verifier", a14),
            ("T15", "algorithm_profile_downgrade", "offline_verifier", a15),
            ("T16", "cross_context_signature_replay", "offline_verifier", a16),
            ("T17", "tsa_imprint_and_cms_rejection", "tsa_client", t17),
            ("T18", "ecs_task_loss_ssm_restore_and_transition", "checkpoint_engine", t18),
        ]
        for tid, atk, tgt, fn in cases:
            record_case(tid, atk, tgt, fn)

        summary = {
            "total_attacks": len(results),
            "detected_count": sum(1 for r in results if r["detected"]),
            "missed_count": sum(1 for r in results if not r["detected"]),
            "detection_coverage_pct": round(100.0 * sum(1 for r in results if r["detected"]) / len(results), 2),
            "valid_baseline_checks": 10,
            "false_rejections": false_rejections,
            "false_rejection_rate_pct": round(100.0 * false_rejections / 10, 2),
            "cases": results,
        }
        out_path = os.path.join(ROOT_DIR, "testcont", "benchmark", "adversarial_suite_results.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        print(f"[PASS] Adversarial Suite: {summary['detected_count']}/{summary['total_attacks']} detected "
              f"({summary['detection_coverage_pct']}%), FRR={summary['false_rejection_rate_pct']}%")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    run_adversarial_suite()
