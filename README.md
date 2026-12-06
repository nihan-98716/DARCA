# DARCA — Digital Artifact & Records Custody Architecture

[![DARCA CI/CD Pipeline](https://github.com/nihan-98716/DARCA/actions/workflows/ci.yml/badge.svg)](https://github.com/nihan-98716/DARCA/actions/workflows/ci.yml)

**DARCA** is a cloud-native digital evidence custody, provenance, and pre-intake forensic triage architecture designed to support selected practices in **ISO/IEC 27037:2012**, **Federal Rules of Evidence (FRE) 902(13)–(14)**, and **FRE 702**.

---

## Core Architecture

```mermaid
flowchart LR
    subgraph Edge["1. Edge & Intake"]
        UI["Custodian / Examiner UI<br/>(React + Vite, JWT + TOTP MFA + RBAC)"]
        MIME["MIME Forensic Dispatcher<br/>(ELA, 2D-FFT, 8x8 DCT, ConvNeXtMaskNet, SRNetBoss)"]
    end

    subgraph Compute["2. Compute (AWS ECS Fargate)"]
        PQC["Hybrid PQC Suite<br/>Event: Ed25519 + ML-DSA-65<br/>Epoch: P-256 / Ed25519 + ML-DSA-65"]
        MERKLE["Merkle Selective-Disclosure Engine<br/>(64 KiB Chunks + Blinded-Leaf HMAC)"]
        VOL["Task-Local Checkpoint Volume<br/>(/data/checkpoints — Ephemeral)<br/>ML-DSA-65 Key (AES-256-GCM + Argon2id)"]
    end

    subgraph Storage["3. Storage & Anchoring"]
        RDS["Amazon RDS (PostgreSQL)<br/>Custody Ledger & Row HMAC"]
        S3["Amazon S3 Object Lock<br/>COMPLIANCE Mode (365d)"]
        KMS["AWS KMS (ECC_NIST_P256)<br/>Epoch P-256 Signing"]
        TSA["RFC 3161 TSA (freetsa.org)<br/>Classical X.509 PKI"]
    end

    OFF["Independent Verification (Offline)<br/>verify_offline.py<br/>Signature: O(1) w.r.t. N | Hashing: O(N)"]

    UI --> PQC
    MIME --> MERKLE
    PQC -->|ML-DSA key access| VOL
    MERKLE <-->|Checkpoint read/write| VOL
    PQC -->|App-mediated write| RDS
    PQC --> S3
    PQC --> KMS
    PQC -.-> TSA
    S3 -.-> OFF
```

1. **Event-Level Hybrid Post-Quantum Signatures** (`security/crypto_engine.py`)
   - Every custody event is signed sequentially with **Ed25519 (RFC 8032)** and **NIST FIPS 204 ML-DSA-65** (`cryptography >= 44.0.0`, tested on `50.0.1`).
   - Custodian private keys are protected at rest via **AES-256-GCM** envelope encryption and **Row-Level HMAC-SHA256** integrity tags bound to `user_id`.

2. **Cloud-Enforced WORM Epoch Checkpoints** (`security/checkpoint_engine.py`, `infra/terraform/main.tf`)
   - Periodically aggregates $M$ custody record hashes into a binary Merkle root $R_t$, signs the state digest with **AWS KMS `ECC_NIST_P256`** (or local Ed25519 fallback) + mandatory **ML-DSA-65** (`audit_authority_mldsa.key`, encrypted with AES-256-GCM + Argon2id KEK), obtains an **RFC 3161** external timestamp (`freetsa.org`, classical X.509 PKI), and persists the checkpoint to **Amazon S3 Object Lock (`COMPLIANCE` mode, 365-day retention)**.
   - Local $O(1)$ epoch signature verification runs on CPU using the archived `audit_authority_mldsa.pub` key without requiring a KMS API call.

3. **Blinded-Leaf Merkle Selective-Disclosure Redaction** (`security/zk_redaction.py`)
   - Normalizes text exhibits as UTF-8 LF-delimited lines committed with per-leaf 256-bit blinding keys (`DARCA-LEAF-v2`, `DARCA-NODE-v2`), enabling verifiable exhibit redaction against the genesis root without exposing sealed lines.

4. **MIME-Aware Forensic Triage Dispatcher** (`security/forensics_dispatcher.py`, `security/semantic_assessor.py`)
   - Routes intake artifacts to format-appropriate analyzers: **ELA**, **2D-FFT**, **8×8 DCT**, dual-stream **ConvNeXtMaskNet** splicing scorer, 8-view $D_4$-TTA **SRNetBoss** steganalysis, **PNG** CRC-32/trailing-byte audit (`security/png_forensics.py`), **PDF** incremental xref/post-signature edit audit (`security/pdf_forensics.py`), and **MP4** atom forensics.

5. **Cloud Infrastructure & RBAC** (`Backend/`, `frontend-react/`, `infra/terraform/`)
   - **AWS ECS Fargate** + **Amazon RDS (PostgreSQL)** + **Amazon S3 (SSE-KMS + Object Lock)** + **AWS KMS**.
   - 5-role RBAC (`ADMIN`, `EXAMINER`, `CUSTODIAN`, `AUDITOR`, `VIEWER`) with JWT `jti` revocation, RFC 6238 TOTP MFA, SIEM webhooks, Prometheus `/metrics`, and standalone offline verification (`verify_offline.py`).

---

## Repository Structure

```text
DARCA/
├── Backend/                  # Flask API, PostgreSQL/SQLite DB layer, auth, S3/KMS storage
├── frontend-react/           # React + Vite + Tailwind custody & verification UI
├── security/                 # Hybrid PQC (Ed25519 + ML-DSA-65), Merkle redaction, WORM checkpoints, forensic triage
├── infra/terraform/          # AWS Terraform (ECS Fargate, RDS PostgreSQL, S3 Object Lock, KMS)
├── testcont/                 # RBAC, mitigation, pre-deploy AWS-wiring tests & benchmark scripts/JSONs
│   └── benchmark/            # Cryptographic & forensic evaluation scripts and raw JSON outputs
├── docs/                     # Model training configs, benchmark notes, and architecture docs
├── paper/                    # FSIDI LaTeX manuscript, BibTeX, and 300 DPI figures
├── verify_offline.py         # Standalone offline evidence & checkpoint verifier
└── docker-compose.yml        # Local containerized stack
```

---

## Quick Verification & Reproduction

### 1. Run Cryptographic, RBAC, Mitigation, and AWS-Wiring Tests
```bash
pip install -r Backend/requirements.txt
python security/test_crypto.py
python testcont/test_rbac.py
python testcont/test_all_mitigations.py
python testcont/test_predeploy_features.py
python testcont/test_adversarial_suite.py
```

### 2. Reproduce Cryptographic Benchmarks
```bash
python testcont/benchmark/benchmark_crypto_overhead.py
```
Raw outputs are stored in `testcont/benchmark/interleaved_final_bench.json` and `testcont/benchmark/paired_signing_raw_trials.json`.

### 3. Forensic Model Configurations & Outputs
- Training & evaluation configurations for **ConvNeXtMaskNet** and **SRNetBoss**: [`docs/model_training_config.md`](docs/model_training_config.md)
- Benchmark outputs: `testcont/benchmark/table1_clean_results.json`, `testcont/benchmark/canonical_table3_fig6.json`, `testcont/benchmark/phase4_stress_results.json`, `testcont/benchmark/phase5_phase6_results.json`

### 4. Frontend Lint & Build
```bash
cd frontend-react
npm ci
npm run lint
npm run build
```

---

## Citation & Authors
- **M Nihan Anoop** (Corresponding Author) — Department of Electronics and Communications Engineering, Amrita Vishwa Vidyapeetham, Chennai, India (`nihananoop2020@gmail.com`)
- **Adithi Suresh** — Department of Computer Science and Engineering, Amrita Vishwa Vidyapeetham, Chennai, India (`adithisuresh22@gmail.com`)
- **Sita Devi Bharatula** — Department of Electronics and Communications Engineering, Amrita Vishwa Vidyapeetham, Chennai, India (`b_sitadevi@ch.amrita.edu`)
