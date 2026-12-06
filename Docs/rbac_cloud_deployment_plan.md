# DARC-X / DARCA: RBAC & Cloud Deployment Architecture Plan

**Target State**: Multi-Tenant, Role-Based Access Control (RBAC) Digital Forensics & Chain-of-Custody Platform  
**Deployment Model**: Containerized Cloud-Native (AWS ECS/EKS, GCP Cloud Run/GKE, or Azure Container Apps)

---

## 1. Role-Based Access Control (RBAC) Model

### 1.1 Platform Roles & Permission Matrix

| Capability / Endpoint | `ADMIN` | `EXAMINER` | `CUSTODIAN` | `AUDITOR` | `VIEWER` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Manage users, roles, org settings | Yes | No | No | No | No |
| Revoke / approve key rotation | Yes | Self | Self | No | No |
| Ingest genesis evidence (`CREATE`) | Yes | Yes | Yes | No | No |
| Record `TRANSFER` / `MODIFY` / `REDACT` | Yes | Yes | Assigned cases | No | No |
| Run forensics (`/forensics`, `/ela`, `/frequency_analysis`) | Yes | Yes | Assigned cases | Yes | No |
| Verify chain (`/verify`) | Yes | Yes | Yes | Yes | Yes |
| Export Court Dossier & Offline Bundle | Yes | Yes | Assigned cases | Yes | No |
| Trigger / audit Epoch Checkpoints | Yes | No | No | Yes | Read-only |
| `POST /api/reset` | Disabled in prod | No | No | No | No |

### 1.2 Authentication & Session Flow
- **Identity Provider (IdP)**: OIDC / OAuth2 (Auth0, AWS Cognito, Keycloak, or Google Identity) issuing short-lived RS256/ES256 JWTs (`15 min` access token + `HttpOnly` refresh cookie).
- **Separation of Login vs. Signing Custody**:
  - **Platform Auth (JWT)**: Proves who is logged in and enforces RBAC (`role`, `org_id`, `user_id`) via a Flask `@require_role(...)` decorator.
  - **Cryptographic Signing (Zero-Knowledge Passphrase)**: Custodian private keys remain wrapped with **Argon2id + AES-256-GCM** (`v2` envelope). Even an `ADMIN` or compromised server cannot forge a custodian's Ed25519/ML-DSA-65 signature without their signing passphrase.

---

## 2. Database & Storage Migration (SQLite -> Cloud-Native)

### 2.1 Relational Database (PostgreSQL 16+)
Migrate `backend/db.py` from SQLite (`darca.db (legacy: veritrace.db)`) to **Managed PostgreSQL** (RDS / Cloud SQL) using SQLAlchemy + Alembic migrations:
- Add `organizations` table (`id`, `name`, `created_at`).
- Extend `users` table with `org_id`, `email` (unique), `role`, `auth_subject`, `mfa_enabled`, `created_at`.
- Add `cases` and `case_assignments` tables (`case_id`, `user_id`, `case_role`) for object-level authorization on `files`.
- Add `audit_logs` table recording every API access, failed auth, key revocation, and dossier export.
- Enable **Row-Level Security (RLS)** on `files`, `ledger_records`, and `cases` scoped by `org_id`.

### 2.2 Evidence & Checkpoint Storage (Object Storage + WORM)
- **Evidence Payloads (`UPLOAD_DIR`)**: Replace local disk with **S3 / GCS** (`s3://<bucket>/<org_id>/<file_id>/<version>_<secure_filename>`), encrypted at rest with KMS (`SSE-KMS`) and accessed via short-lived pre-signed URLs or streaming workers.
- **Detached Checkpoints (`CHECKPOINT_DIR`)**: Export epoch checkpoints to a **separate AWS account / S3 bucket with Object Lock (WORM Compliance Mode)** so even a host or primary-DB compromise cannot delete or backdate checkpoints.
- **Audit Authority Key (`audit_authority.key`)**: Move from local PEM file to **Cloud KMS / HSM** (e.g., AWS KMS `ECC_NIST_P256` or Ed25519 HSM) for signing epoch digests.

---

## 3. Asynchronous Workers & Non-Blocking Forensics

- Move heavy/external operations off synchronous HTTP request threads into a **Celery / Cloud Tasks / SQS** worker queue:
  1. **RFC 3161 TSA Notarization**: Enqueue `request_timestamp_token()` asynchronously and patch `tsa_certified_utc` / `tst_token_b64` upon completion, keeping `/upload` and `/action` sub-200ms.
  2. **Media Forensics & Dossier Rendering**: Offload 2D-FFT, Block-DCT, and PDF/A dossier generation for large files (>10 MB) to worker containers.

---

## 4. Cloud Deployment Topology

```
[Browser / React SPA]
        │ HTTPS (TLS 1.3)
        ▼
[Cloud Load Balancer / WAF] ──► Rate Limiting & DDoS Protection
        │
        ├──► [Frontend Nginx Container] (Static React Dist + /api proxy)
        │
        └──► [Backend Gunicorn Cluster] (2+ Replicas, Stateless, /api/health)
                   ├──► [Managed PostgreSQL] (Multi-AZ, TLS enforced)
                   ├──► [Redis / SQS] (Async TSA & Forensics Workers)
                   ├──► [S3 Evidence Bucket] (SSE-KMS, Private)
                   └──► [S3 Checkpoint Bucket] (Object Lock WORM + KMS Signer)
```

---

## 5. Phased Implementation Roadmap

| Phase | Scope | Key Deliverables |
| :--- | :--- | :--- |
| **Phase 1: Auth & RBAC** | JWT middleware, `role` & `case_assignments` schema | `@require_role`, Login UI, Case-scoped queries |
| **Phase 2: DB & Storage** | PostgreSQL + Alembic + S3 adapter | Replace SQLite & local `uploads/` |
| **Phase 3: WORM Witness** | S3 Object Lock + KMS checkpoint signer | Independent witness bucket & KMS IAM policy |
| **Phase 4: Async & Observability** | Background TSA/forensics queue + structured logs | OpenTelemetry traces, Prometheus metrics, SIEM export |
