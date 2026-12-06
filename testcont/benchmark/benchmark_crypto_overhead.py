"""
DARC-X Empirical Cryptographic & Scalability Overhead Benchmark
Measures keygen, signing, chain verification (10 to 1,000 hops), key/signature byte sizes,
Argon2id KDF latency, and detached checkpoint verification latency across:
- Ed25519 (RFC 8032)
- ML-DSA-65 (FIPS 204)
- Hybrid (Ed25519 + ML-DSA-65)
"""
import os
import sys
import json
import time
import tempfile

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "security"))

from crypto_engine import (
    generate_keypair,
    pubkey_to_str,
    encrypt_private_key_with_passphrase,
    derive_kek,
    create_record,
    verify_chain,
    hash_file_bytes,
)
from checkpoint_engine import create_checkpoint, verify_ledger_against_checkpoints


def run_crypto_overhead_benchmark():
    results = {"algorithms": {}, "argon2id": {}, "checkpoints": {}}
    payload = b"DARC-X benchmark forensic payload " * 64
    chash = hash_file_bytes(payload)

    for algo in ("ed25519", "mldsa65", "hybrid"):
        t0 = time.perf_counter()
        priv, pub = generate_keypair(algo=algo)
        keygen_ms = (time.perf_counter() - t0) * 1000.0

        pub_bytes = len(pubkey_to_str(pub).encode("utf-8"))

        # Measure per-record signing latency over 20 records
        sign_times = []
        sample_rec = None
        prev_h = None
        for i in range(20):
            ts = time.perf_counter()
            rec = create_record(
                file_id="bench-file",
                file_content_hash=chash,
                prev_record_hash=prev_h,
                action_type="CREATE" if i == 0 else "TRANSFER",
                actor_id="bench-actor",
                private_key=priv,
            )
            sign_times.append((time.perf_counter() - ts) * 1000.0)
            prev_h = rec["record_hash"]
            sample_rec = rec

        sig_hex_len = len(sample_rec.get("signature", "")) + len(sample_rec.get("mldsa_signature", ""))
        sig_bytes = sig_hex_len // 2

        # Chain verification latency across 10, 50, 100, 500, 1000 hops
        hop_counts = [10, 50, 100, 500, 1000]
        # Build 1000-hop chain once
        chain = []
        ph = None
        for i in range(1000):
            r = create_record(
                file_id="bench-scale",
                file_content_hash=chash,
                prev_record_hash=ph,
                action_type="CREATE" if i == 0 else "TRANSFER",
                actor_id="bench-actor",
                private_key=priv,
            )
            chain.append(r)
            ph = r["record_hash"]

        verify_latencies = {}
        for n_hops in hop_counts:
            tv0 = time.perf_counter()
            res = verify_chain(chain[:n_hops], {"bench-actor": pub}, chash)
            assert res["valid"] is True
            verify_latencies[str(n_hops)] = round((time.perf_counter() - tv0) * 1000.0, 2)

        results["algorithms"][algo] = {
            "keygen_ms": round(keygen_ms, 3),
            "avg_sign_ms": round(sum(sign_times) / len(sign_times), 3),
            "pubkey_serialized_bytes": pub_bytes,
            "signature_bytes": sig_bytes,
            "verify_chain_ms_by_hops": verify_latencies,
        }

    # Argon2id KDF timing (64 MiB, iterations=3, lanes=4)
    salt = os.urandom(32)
    tk0 = time.perf_counter()
    derive_kek("benchmark-passphrase-2026", salt)
    results["argon2id"] = {
        "memory_kib": 65536,
        "iterations": 3,
        "lanes": 4,
        "derive_kek_ms": round((time.perf_counter() - tk0) * 1000.0, 2),
    }

    # Checkpoint creation & verification timing at 1000 records
    with tempfile.TemporaryDirectory() as tmp_cp:
        recs_1000 = [{"record_hash": r["record_hash"], "timestamp": r["timestamp"]} for r in chain]
        tc0 = time.perf_counter()
        create_checkpoint(recs_1000, checkpoint_dir=tmp_cp)
        cp_create_ms = (time.perf_counter() - tc0) * 1000.0

        tv0 = time.perf_counter()
        cp_res = verify_ledger_against_checkpoints(recs_1000, checkpoint_dir=tmp_cp)
        cp_verify_ms = (time.perf_counter() - tv0) * 1000.0
        assert cp_res["valid"] is True
        results["checkpoints"] = {
            "record_count": 1000,
            "create_ms": round(cp_create_ms, 2),
            "verify_ms": round(cp_verify_ms, 2),
        }

    out_path = os.path.join(os.path.dirname(__file__), "crypto_overhead_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print("[CRYPTO OVERHEAD BENCHMARK COMPLETE]")
    print(json.dumps(results, indent=2))
    return results


if __name__ == "__main__":
    run_crypto_overhead_benchmark()
