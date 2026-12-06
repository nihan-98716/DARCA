# Security Policy — DARCA

## Supported Version
This repository accompanies the *Forensic Science International: Digital Investigation* (FSI:DI) manuscript for **DARCA** (*Digital Artifact & Records Custody Architecture*).

## Cryptographic & Custody Security Architecture
- **Event Signatures**: Dual independent **Ed25519 (RFC 8032)** + **NIST FIPS 204 ML-DSA-65** signatures over canonical SHA-256 event digests (`security/crypto_engine.py`).
- **Epoch Checkpoints**: **AWS KMS `ECC_NIST_P256`** (or Ed25519 fallback) + mandatory **ML-DSA-65** (`audit_authority_mldsa.key` encrypted at rest via **AES-256-GCM** under an **Argon2id**-derived KEK), anchored to **Amazon S3 Object Lock (`COMPLIANCE` mode, 365-day retention)** and **RFC 3161 TSA** (`freetsa.org`, classical X.509 PKI).
- **Custodian Key Protection**: AES-256-GCM envelope encryption with Row-Level HMAC-SHA256 integrity tags bound to `user_id`.
- **Selective Disclosure**: Blinded-leaf Merkle commitments (`DARCA-LEAF-v2`, `DARCA-NODE-v2`) with per-leaf 256-bit HMAC keys (`security/zk_redaction.py`).
- **Access Control**: 5-role RBAC (`ADMIN`, `EXAMINER`, `CUSTODIAN`, `AUDITOR`, `VIEWER`), JWT `jti` revocation, RFC 6238 TOTP MFA, and sliding-window rate limiting.

## Known Operational Boundaries
- In the tested single-task AWS ECS Fargate deployment, `/data/checkpoints` uses task-local ephemeral storage (not Amazon EFS); `audit_authority_mldsa.key` does not persist across task replacement without durable storage or external backup, and automated authenticated transition chains between replacement authority keys are not implemented.
- External RFC 3161 TSA tokens rely on classical X.509 PKI.

## Reporting a Vulnerability
Please report security vulnerabilities privately to the corresponding author:
- **M Nihan Anoop** — `nihananoop2020@gmail.com`

Do not open public GitHub issues for undisclosed security vulnerabilities.
