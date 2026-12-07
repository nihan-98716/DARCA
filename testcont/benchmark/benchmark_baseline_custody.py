"""
Fair Conventional Custody Baseline vs. DARCA Benchmark.
Uses identical evidence inputs, hardware, Python 3.11 runtime, and 50-trial warmed loops
to compare a conventional SHA-256 hash-chain + checkpoint baseline against DARCA.
"""
import hashlib
import json
import os
import shutil
import statistics
import sys
import tempfile
import time

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT_DIR, "security"))

import checkpoint_engine
import crypto_engine


def _baseline_create_record(file_id: str, file_hash: str, prev_hash: str | None, action: str, actor: str) -> dict:
    rec = {
        "file_id": file_id,
        "file_content_hash": file_hash,
        "prev_record_hash": prev_hash,
        "action_type": action,
        "actor_id": actor,
        "timestamp": time.time(),
    }
    raw = json.dumps(rec, sort_keys=True).encode("utf-8")
    rec["record_hash"] = hashlib.sha256(raw).hexdigest()
    return rec


def _baseline_verify_chain(records: list[dict], expected_file_hash: str) -> bool:
    prev = None
    for r in records:
        if r["prev_record_hash"] != prev:
            return False
        body = {k: v for k, v in r.items() if k != "record_hash"}
        calc = hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()
        if calc != r["record_hash"]:
            return False
        prev = r["record_hash"]
    return bool(records) and records[-1]["file_content_hash"] == expected_file_hash


def _baseline_create_checkpoint(records: list[dict], cp_dir: str, epoch: int) -> dict:
    root = checkpoint_engine.compute_merkle_root([r["record_hash"] for r in records])
    cp = {
        "epoch": epoch,
        "record_count": len(records),
        "latest_record_hash": records[-1]["record_hash"],
        "merkle_root": root,
    }
    with open(os.path.join(cp_dir, f"baseline_cp_{epoch}.json"), "w", encoding="utf-8") as f:
        json.dump(cp, f)
    return cp


def run_benchmark():
    tmpdir = tempfile.mkdtemp(prefix="darca_base_")
    try:
        ev_bytes = os.urandom(4096)
        ev_hash = hashlib.sha256(ev_bytes).hexdigest()
        priv, pub = crypto_engine.generate_keypair(algo="hybrid")

        # Warmup
        for _ in range(10):
            _baseline_create_record("w", ev_hash, None, "INTAKE", "u1")
            crypto_engine.create_record("w", ev_hash, None, "INTAKE", "u1", priv)

        # 1. Event insertion latency (50 trials)
        priv_ed, pub_ed = crypto_engine.generate_keypair(algo="ed25519")
        for _ in range(10):
            crypto_engine.create_record("w", ev_hash, None, "INTAKE", "u1", priv_ed)

        base_ev_ms, ed_ev_ms, darca_ev_ms = [], [], []
        base_sample, ed_sample, darca_sample = None, None, None
        for i in range(50):
            t0 = time.perf_counter_ns()
            base_sample = _baseline_create_record(f"f-{i}", ev_hash, None, "INTAKE", "u1")
            t1 = time.perf_counter_ns()
            base_ev_ms.append((t1 - t0) / 1e6)

            e0 = time.perf_counter_ns()
            ed_sample = crypto_engine.create_record(f"f-{i}", ev_hash, None, "INTAKE", "u1", priv_ed)
            e1 = time.perf_counter_ns()
            ed_ev_ms.append((e1 - e0) / 1e6)

            d0 = time.perf_counter_ns()
            darca_sample = crypto_engine.create_record(f"f-{i}", ev_hash, None, "INTAKE", "u1", priv)
            d1 = time.perf_counter_ns()
            darca_ev_ms.append((d1 - d0) / 1e6)

        base_ev_bytes = len(json.dumps(base_sample).encode("utf-8"))
        ed_ev_bytes = len(json.dumps(ed_sample).encode("utf-8"))
        darca_ev_bytes = len(json.dumps(darca_sample).encode("utf-8"))

        # Build 100-hop chains for checkpoint & verification comparison
        base_chain, ed_chain, darca_chain = [], [], []
        b_prev, e_prev, d_prev = None, None, None
        for i in range(100):
            br = _baseline_create_record("chain-100", ev_hash, b_prev, "TRANSFER" if i else "INTAKE", "u1")
            b_prev = br["record_hash"]
            base_chain.append(br)

            er = crypto_engine.create_record("chain-100", ev_hash, e_prev, "TRANSFER" if i else "INTAKE", "u1", priv_ed)
            e_prev = er["record_hash"]
            ed_chain.append(er)

            dr = crypto_engine.create_record("chain-100", ev_hash, d_prev, "TRANSFER" if i else "INTAKE", "u1", priv)
            d_prev = dr["record_hash"]
            darca_chain.append(dr)

        # 2. Checkpoint creation latency (20 trials, 100 records)
        cp_base_dir = os.path.join(tmpdir, "cp_base")
        cp_ed_dir = os.path.join(tmpdir, "cp_ed")
        cp_darca_dir = os.path.join(tmpdir, "cp_darca")
        os.makedirs(cp_base_dir, exist_ok=True)
        os.makedirs(cp_ed_dir, exist_ok=True)
        os.makedirs(cp_darca_dir, exist_ok=True)
        checkpoint_engine.create_checkpoint(darca_chain, checkpoint_dir=cp_darca_dir)  # warmup keygen

        base_cp_ms, ed_cp_ms, darca_cp_ms = [], [], []
        for i in range(20):
            t0 = time.perf_counter_ns()
            _baseline_create_checkpoint(base_chain, cp_base_dir, i + 1)
            t1 = time.perf_counter_ns()
            base_cp_ms.append((t1 - t0) / 1e6)

            e0 = time.perf_counter_ns()
            _baseline_create_checkpoint(ed_chain, cp_ed_dir, i + 1)
            e1 = time.perf_counter_ns()
            ed_cp_ms.append((e1 - e0) / 1e6)

            d0 = time.perf_counter_ns()
            checkpoint_engine.create_checkpoint(darca_chain, checkpoint_dir=cp_darca_dir)
            d1 = time.perf_counter_ns()
            darca_cp_ms.append((d1 - d0) / 1e6)

        # 3. 100-hop verification latency (20 trials)
        base_ver_ms, ed_ver_ms, darca_ver_ms = [], [], []
        for _ in range(20):
            t0 = time.perf_counter_ns()
            assert _baseline_verify_chain(base_chain, ev_hash)
            t1 = time.perf_counter_ns()
            base_ver_ms.append((t1 - t0) / 1e6)

            e0 = time.perf_counter_ns()
            evr = crypto_engine.verify_chain(ed_chain, {"u1": pub_ed}, ev_hash)
            assert evr["valid"] is True
            e1 = time.perf_counter_ns()
            ed_ver_ms.append((e1 - e0) / 1e6)

            d0 = time.perf_counter_ns()
            vr = crypto_engine.verify_chain(darca_chain, {"u1": pub}, ev_hash)
            assert vr["valid"] is True
            d1 = time.perf_counter_ns()
            darca_ver_ms.append((d1 - d0) / 1e6)

        out = {
            "baseline_event_mean_ms": round(statistics.mean(base_ev_ms), 3),
            "baseline_event_median_ms": round(statistics.median(base_ev_ms), 3),
            "ed25519_event_mean_ms": round(statistics.mean(ed_ev_ms), 3),
            "ed25519_event_median_ms": round(statistics.median(ed_ev_ms), 3),
            "darca_event_mean_ms": round(statistics.mean(darca_ev_ms), 3),
            "darca_event_median_ms": round(statistics.median(darca_ev_ms), 3),
            "baseline_event_bytes": base_ev_bytes,
            "ed25519_event_bytes": ed_ev_bytes,
            "darca_event_bytes": darca_ev_bytes,
            "baseline_checkpoint_100_mean_ms": round(statistics.mean(base_cp_ms), 3),
            "baseline_checkpoint_100_median_ms": round(statistics.median(base_cp_ms), 3),
            "ed25519_checkpoint_100_mean_ms": round(statistics.mean(ed_cp_ms), 3),
            "ed25519_checkpoint_100_median_ms": round(statistics.median(ed_cp_ms), 3),
            "darca_checkpoint_100_mean_ms": round(statistics.mean(darca_cp_ms), 3),
            "darca_checkpoint_100_median_ms": round(statistics.median(darca_cp_ms), 3),
            "baseline_verify_100_mean_ms": round(statistics.mean(base_ver_ms), 3),
            "baseline_verify_100_median_ms": round(statistics.median(base_ver_ms), 3),
            "ed25519_verify_100_mean_ms": round(statistics.mean(ed_ver_ms), 3),
            "ed25519_verify_100_median_ms": round(statistics.median(ed_ver_ms), 3),
            "darca_verify_100_mean_ms": round(statistics.mean(darca_ver_ms), 3),
            "darca_verify_100_median_ms": round(statistics.median(darca_ver_ms), 3),
        }
        out_path = os.path.join(os.path.dirname(__file__), "baseline_comparison_results.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2)
        print("BASELINE_BENCH_OK:", json.dumps(out))
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    run_benchmark()
