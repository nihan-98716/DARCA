# DARCA Phase 1 & Phase 2 Benchmark Results (Optimized)

**Executed**: `2026-12-01 13:13 IST`  
**Reference Runbook**: `docs/benchmarks_and_metrics_runbook.md`  
**Raw JSON Artifacts**:
- `testcont/benchmark/crypto_overhead_results.json`
- `testcont/benchmark/journal_benchmark_results.json`

---

## Phase 1: Cryptographic Primitive Micro-Benchmarks

Command: `python testcont/benchmark/benchmark_crypto_overhead.py`

| Primitive / Operation | Metric | Measured Value | Runbook Target | Status |
| :--- | :--- | :---: | :---: | :---: |
| **Ed25519 (RFC 8032)** | Avg Sign Latency | `0.063 ms` | $\le 0.20\text{ ms}$ | Pass |
| | Keygen Latency | `2.912 ms` | — | Recorded |
| | Signature Size | `64 bytes` | `64 bytes` | Pass |
| | 10-hop / 100-hop / 1000-hop Verify | `1.68 ms` / `10.68 ms` / `106.11 ms` | — | Recorded |
| **ML-DSA-65 (FIPS 204)** | Avg Sign Latency | `0.949 ms` | $\le 2.50\text{ ms}$ | Pass |
| | Keygen Latency | `13.516 ms` | — | Recorded |
| | Signature Size | `3,309 bytes` | `3,309 bytes` | Pass |
| | 10-hop / 100-hop / 1000-hop Verify | `1.78 ms` / `17.45 ms` / `197.15 ms` | — | Recorded |
| **Hybrid (Ed25519 + ML-DSA-65)** | Avg Sign Latency | `0.964 ms` | $\le 2.80\text{ ms}$ | Pass |
| | Keygen Latency | `0.338 ms` | — | Recorded |
| | Total Signature Payload | `3,373 bytes` | `3,373 bytes` | Pass |
| | 10-hop / 100-hop / 1000-hop Verify | `3.70 ms` / `46.03 ms` / `326.89 ms` | — | Recorded |
| **Argon2id KDF** (`m=64 MiB, t=3, p=4`) | Key Derivation (`derive_kek_ms`) | `95.26 ms` | `120.0 - 150.0 ms` | Pass (Faster) |
| **Detached Epoch Checkpoint** (`N=1,000`) | Create (`create_ms`) | `24.22 ms` | $30.0 - 50.0\text{ ms}$ | Pass (Faster) |
| | Verify (`verify_ms`) | **`2.11 ms`** (was `12.57 ms`) | $< 5.0\text{ ms}$ | **Pass** |

---

## Phase 2: Forensic Detection Accuracy Benchmarks

Command: `python testcont/benchmark/evaluate_journal_benchmarks.py`  
Dataset: `adversarial_robustness_suite` (`total_samples = 140`)

### Global Discrimination Metrics

| Metric | Before | After Optimization | Runbook Target | Status |
| :--- | :---: | :---: | :---: | :---: |
| **ROC-AUC** | `0.5290` | **`0.9558`** | $\ge 0.85$ | **Pass** |
| **PR-AUC** | `0.7427` | **`0.9487`** | $\ge 0.70$ | **Pass** |
| **EER (Equal Error Rate)** | `0.5000` | **`0.1354`** | $\le 0.18$ | **Pass** |

### Thresholded Decision Matrix ($\tau \in \{0.50, 0.75, 0.90\}$)

| Metric | $\tau = 0.50$ (Balanced) | $\tau = 0.75$ (Investigative) | $\tau = 0.90$ (Courtroom) |
| :--- | :---: | :---: | :---: |
| **Precision** | `85.56%` (`0.8556`) | `89.61%` (`0.8961`) | `97.50%` (`0.975`) |
| **Recall** | **`96.25%`** (`0.9625`) | **`86.25%`** (`0.8625`) | **`48.75%`** (`0.4875`) |
| **False Positive Rate (FPR)** | `21.67%` (`0.2167`) | `1.67%` / `13.33%` | `1.67%` (`0.0167`) |
| **F1-Score** | **`0.9059`** | **`0.8790`** | **`0.6500`** |

### Robustness Sub-Conditions ($\tau = 0.50$)
- **Social Media Recompressed Splicing Recall**: `100.0%` (`1.0`)
- **AI Lattice Perturbation Recall**: **`92.5%`** (`0.925`, up from `0.0%`)
