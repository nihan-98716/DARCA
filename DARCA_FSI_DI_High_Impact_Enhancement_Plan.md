# DARCA Manuscript Enhancement Plan
## High-Impact Improvements for the FSI:DI Submission Candidate

**Document purpose:** A practical implementation and evaluation plan for strengthening the existing DARCA research system and manuscript while keeping the revised paper within an approximately 28-page target.

**Target journal:** *Forensic Science International: Digital Investigation* (FSI:DI)  
**Current manuscript baseline:** 26 pages  
**Target revised manuscript:** Approximately 27–28 pages  
**Primary constraint:** Preserve the custody-first research contribution. Avoid scope expansion, unnecessary architecture growth, and unsupported claims.  
**Infrastructure constraint:** Work within the existing AWS deployment and Free Tier / credit budget. Run expensive or repeatable experiments locally wherever possible.

---

# 1. Executive Summary

The objective is not to make DARCA larger by adding more features. The objective is to make the existing system's central claims more convincing through focused implementation improvements and reproducible experiments.

The current manuscript is already substantial. Therefore, the enhancement strategy should concentrate on five areas:

1. **Adversarial integrity testing**
2. **Key lifecycle and revocation**
3. **Crash recovery and consistency**
4. **Independent offline verification**
5. **Merkle scalability benchmarking**

These improvements directly support the existing custody architecture and its claims about integrity, provenance, cryptographic trust, selective disclosure, and independent verification.

The recommended approach is to implement and test these improvements first, then include only the strongest results in the manuscript. The rest of the engineering work can remain in the public repository, implementation documentation, or supplementary material.

## 1.1 Target outcome

At the end of this plan, DARCA should have:

- A repeatable adversarial test suite for custody-integrity mechanisms.
- A documented key lifecycle process, including rotation and revocation.
- A tested recovery strategy for partial failures across storage, database, signing, checkpointing, and timestamping operations.
- An offline verifier that produces clear and differentiated verification outcomes.
- A reproducible Merkle performance evaluation across increasing tree sizes.
- A concise manuscript update supported by actual experimental results.

## 1.2 Manuscript length target

| Item | Target |
|---|---:|
| Current manuscript | 26 pages |
| Preferred revised length | 27 pages |
| Maximum planning target | 28 pages |
| Recommended added space | Approximately 1–2 pages |

The 28-page figure is a project planning target, not a statement of the journal's official page limit. Check the current journal author guidelines and article-type requirements before submission.

---

# 2. Guiding Principles

All changes should follow these principles.

## 2.1 Preserve the existing research contribution

DARCA should remain a forensic evidence custody, integrity, provenance, and verification architecture.

Do not turn the paper into:

- A general image-forgery detection paper.
- A broad computer-vision benchmark.
- A survey of post-quantum cryptography.
- A cloud infrastructure engineering paper.
- A collection of unrelated forensic tools.

The forensic dispatcher and analytical modules should remain components within the broader evidence-custody workflow.

## 2.2 Prefer evidence over feature count

A feature should be added to the manuscript only if it produces a meaningful and defensible result.

For every new claim, ask:

- What exact property is being claimed?
- What experiment demonstrates it?
- What is the test input?
- What is the expected result?
- What is the observed result?
- Can another researcher reproduce it?
- What limitations remain?

If a feature cannot be evaluated properly before submission, keep it in the implementation roadmap rather than presenting it as a demonstrated capability.

## 2.3 Keep the AWS footprint small

Use the existing AWS architecture where possible:

- ECS Fargate
- RDS PostgreSQL
- Amazon S3
- S3 Object Lock
- AWS KMS
- Existing IAM roles and policies
- Existing deployment configuration

Do not introduce additional always-on infrastructure merely to perform experiments.

Prefer local development and test environments for:

- Cryptographic tests
- Merkle benchmarks
- Adversarial test execution
- Database transaction and recovery simulations
- Offline verification
- Reproducibility tests

Use AWS only when a test specifically needs to verify actual AWS behavior, such as Object Lock retention, KMS integration, IAM enforcement, or cloud-storage recovery.

---

# 3. Priority Ranking

The five improvements are ranked by their expected relevance to the current manuscript, their ability to produce measurable evidence, and their implementation cost.

| Priority | Improvement | Expected research value | Cost profile | Manuscript space |
|---:|---|---|---|---:|
| 1 | Adversarial integrity testing | Very high | Local | ~0.5 page |
| 2 | Key lifecycle and revocation | Very high | Mostly local | ~0.5 page |
| 3 | Crash recovery and consistency | Very high | Local + limited AWS | ~0.5 page |
| 4 | Independent offline verification | Very high | Local | ~0.5 page |
| 5 | Merkle scalability benchmarking | High | Local | ~0.5 page |

The manuscript space estimates are approximate. Results can be combined into existing tables and paragraphs, so the final addition may be smaller than the sum of these estimates.

---

# 4. Workstream 1 — Adversarial Custody-Integrity Testing

**Priority:** 1 — Highest  
**Primary objective:** Demonstrate that DARCA detects representative attempts to alter, remove, reorder, substitute, or roll back protected custody information.

## 4.1 Why this matters

A custody architecture should not only describe cryptographic protection. It should demonstrate how the system behaves when an attacker or faulty component attempts to modify protected records.

This workstream should produce a repeatable test suite that targets the existing integrity mechanisms:

- Evidence hashing
- Custody event chaining
- Hybrid signatures
- Merkle roots and proofs
- Epoch checkpoints
- Timestamp records
- Key and trust metadata

The purpose is to evaluate the existing architecture, not to introduce a new security subsystem.

## 4.2 Required attack scenarios

Implement at least the following tests, adapting them to the actual data structures and protocol used by the current DARCA implementation.

| Test ID | Attack scenario | Expected detection |
|---|---|---|
| A01 | Modify one byte in original evidence | Evidence digest mismatch |
| A02 | Modify a committed event field | Event hash or signature failure |
| A03 | Delete a custody event | Sequence or chain discontinuity |
| A04 | Reorder custody events | Chain or sequence validation failure |
| A05 | Replace an evidence object | Evidence digest or object-version mismatch |
| A06 | Modify a Merkle leaf | Merkle root mismatch |
| A07 | Alter a Merkle proof | Proof verification failure |
| A08 | Replace a checkpoint signature | Signature verification failure |
| A09 | Substitute a public key | Trust or key-authorization failure |
| A10 | Present an older checkpoint | Rollback detection, if supported by the protocol |
| A11 | Alter timestamp-token data | Timestamp validation failure |
| A12 | Modify disclosure metadata or indices | Disclosure-proof or manifest validation failure |

Do not claim that every attack must be detected by the same mechanism. Record which component detects each attack.

If rollback detection is not currently implemented, classify it as a gap and implement the necessary trusted latest-epoch or monotonic-state mechanism before claiming successful rollback detection.

## 4.3 Suggested test structure

```text
tests/
└── adversarial/
    ├── test_evidence_tampering.py
    ├── test_event_tampering.py
    ├── test_chain_deletion.py
    ├── test_chain_reordering.py
    ├── test_merkle_leaf_tampering.py
    ├── test_merkle_proof_tampering.py
    ├── test_checkpoint_signature.py
    ├── test_public_key_substitution.py
    ├── test_checkpoint_rollback.py
    ├── test_timestamp_tampering.py
    └── test_disclosure_tampering.py
```

Use the actual repository's testing conventions if they differ. Do not reorganize working modules unnecessarily.

## 4.4 Test output format

Each test should produce a structured result.

Example:

```json
{
  "test_id": "A06",
  "attack": "merkle_leaf_modification",
  "target": "epoch_checkpoint",
  "expected_outcome": "REJECT",
  "observed_outcome": "REJECT",
  "detected": true,
  "error_code": "MERKLE_ROOT_MISMATCH"
}
```

The example is illustrative. Use actual error codes and outcomes from the implementation.

## 4.5 Measurements

Report:

- Number of attack cases executed.
- Number correctly detected.
- Number not detected.
- Number of unexpected outcomes.
- False rejection rate on unmodified valid packages.
- Detection time, where meaningful.
- Any attack class not covered by the current implementation.

A simple detection-coverage measure is:

\[
\text{Detection Coverage} =
\frac{\text{Correctly Detected Attack Cases}}
{\text{Total Executed Attack Cases}}
\times 100
\]

Also report false rejections separately:

\[
\text{False Rejection Rate} =
\frac{\text{Valid Packages Incorrectly Rejected}}
{\text{Total Valid Packages Tested}}
\times 100
\]

Do not describe a finite test suite as proof that DARCA is secure against all attacks. State the tested attack classes and their coverage.

## 4.6 Deliverables

- Adversarial test suite.
- Structured test results.
- Summary table of attack classes and outcomes.
- Short explanation of uncovered threats.
- Reproducible command for running the tests.

## 4.7 Manuscript integration

Use the existing security or experimental evaluation section.

Add a compact table with:

- Attack class
- Targeted component
- Detection mechanism
- Observed outcome

Add a short discussion of the results and their limitations.

**Estimated manuscript space:** Approximately half a page.

---

# 5. Workstream 2 — Cryptographic Key Lifecycle and Revocation

**Priority:** 2 — Very high  
**Primary objective:** Demonstrate how DARCA handles key rotation, key retirement, compromise, and historical verification.

## 5.1 Why this matters

A cryptographic custody system needs to establish more than whether a signature is mathematically valid.

It must also establish:

- Which public key was authorized.
- Which key version was active.
- Whether the key was valid under the applicable trust policy.
- Whether the key was subsequently rotated or revoked.
- Whether historical records remain verifiable after rotation.

This workstream should extend the current hybrid-signature design rather than replace it.

## 5.2 Key registry

Introduce or formalize a versioned key registry.

Potential fields:

```json
{
  "key_id": "DARCA-EPOCH-KEY-001",
  "protocol_version": "DARCA-2",
  "signature_profile": "HYBRID-01",
  "classical_algorithm": "Ed25519",
  "pqc_algorithm": "ML-DSA-65",
  "public_key_fingerprint": "...",
  "created_at": "...",
  "activated_at": "...",
  "retired_at": null,
  "status": "ACTIVE",
  "registry_version": 1
}
```

This is a conceptual schema. Align the final representation with the current protocol and canonical serialization format.

The registry should contain public trust information. Do not store private signing keys in the public repository or in an ordinary public manifest.

## 5.3 Key lifecycle states

Define explicit states such as:

- `GENERATED`
- `AUTHORIZED`
- `ACTIVE`
- `ROTATION_PENDING`
- `RETIRED`
- `REVOKED`

Document which transitions are allowed and who is authorized to perform them.

## 5.4 Offline root authority

Where compatible with the current implementation, introduce an offline root-authority utility.

The root private key should not be available to the online application.

It can authorize:

- New signing-key registration.
- Key rotation manifests.
- Key retirement.
- Revocation records.
- Trust-registry updates.

Keep this implementation local initially. It does not require a new AWS service.

## 5.5 Rotation manifest

Create a signed manifest that binds:

- Previous key ID.
- New key ID.
- New public-key fingerprint.
- Algorithm profile.
- Rotation sequence.
- Effective time.
- Authorization evidence.
- Registry version.

The old authorized key and the offline root authority can both approve rotation if that is the selected trust policy.

The protocol must explicitly define what happens if the old key is unavailable or suspected to be compromised. Do not require approval from a compromised key in every recovery scenario.

## 5.6 Revocation and historical verification

Revocation must not automatically invalidate every legitimate historical signature.

The verifier needs a documented policy for:

- Signatures created before revocation.
- Signatures created after revocation.
- Suspected compromise time.
- Trusted timestamp evidence.
- Missing or incomplete key-history records.
- Disputed or uncertain compromise periods.

Do not imply that a claimed signing time alone proves when a signature was created. Bind the policy to the available trusted timestamp and checkpoint evidence.

## 5.7 Required experiments

| Test | Expected result |
|---|---|
| Active authorized key | Signature accepted |
| New key after valid rotation | New signature accepted |
| Historical signature under retired key | Accepted if valid under historical policy |
| New signature under revoked key | Rejected |
| Modified rotation manifest | Rejected |
| Unauthorized key registration | Rejected |
| Public-key substitution | Rejected |
| Missing key-history record | Incomplete or rejected according to policy |

Record the exact policy used for each test.

## 5.8 Deliverables

- Key registry schema.
- Key lifecycle state model.
- Rotation manifest.
- Revocation mechanism.
- Offline root-authority utility, if implemented.
- Historical verification tests.
- Key lifecycle experiment table.

## 5.9 Manuscript integration

Add a concise explanation in the cryptographic architecture or security model.

Include a compact table showing:

- Key lifecycle scenario
- Verification policy
- Observed result

Avoid a long theoretical discussion of cryptographic algorithms. The contribution is the demonstrated lifecycle and trust-management behavior.

**Estimated manuscript space:** Approximately half a page.

---

# 6. Workstream 3 — Crash Recovery and Custody Consistency

**Priority:** 3 — Very high  
**Primary objective:** Demonstrate that partial failures do not cause DARCA to silently report incomplete evidence processing as fully committed or anchored.

## 6.1 Why this matters

DARCA uses multiple components that do not share a single atomic transaction:

- Application processing
- S3 evidence storage
- PostgreSQL custody records
- Cryptographic signing
- S3 checkpoint storage
- External timestamping

A failure between two operations can leave the system in a partially completed state.

The system must preserve an accurate record of what has and has not completed.

## 6.2 Define explicit processing states

Use a state machine consistent with the actual protocol.

Possible states:

```text
RECEIVED
UPLOADED
INTEGRITY_VERIFIED
CUSTODY_COMMITTED
CHECKPOINT_PENDING
CHECKPOINT_ANCHORED
TSA_PENDING
FULLY_ANCHORED
RECOVERY_REQUIRED
```

Do not copy this state sequence blindly. Review the current DARCA workflow and ensure that the states accurately represent its actual operation ordering.

The most important rule is:

**DARCA must never report an evidence item as fully anchored until every required operation for that status has actually succeeded.**

If TSA timestamping is optional or asynchronous under the current protocol, define a separate status that accurately communicates this.

## 6.3 Failure scenarios

Test failures at controlled points.

| Test ID | Failure point | Expected behavior |
|---|---|---|
| F01 | Interrupted S3 upload | Incomplete upload is safely handled |
| F02 | Upload succeeds, DB commit fails | Orphaned upload is reconciled |
| F03 | DB commit succeeds, checkpoint creation fails | Checkpoint remains pending |
| F04 | Hybrid signing fails | Signature is not marked complete |
| F05 | KMS operation unavailable | Explicit failure or documented fallback |
| F06 | Object Lock anchoring fails | Evidence is not reported as anchored |
| F07 | TSA service unavailable | Timestamp remains pending or unavailable |
| F08 | ECS task terminates during processing | Durable state enables recovery |
| F09 | Client retries the same request | Duplicate custody event is prevented |
| F10 | Recovery process runs twice | Recovery remains idempotent |

Use controlled fault injection, test doubles, local services, or dedicated test resources. Do not deliberately disrupt the production deployment.

## 6.4 Idempotency

Introduce an idempotency identifier for client submissions and recovery operations.

The same logical request should not create multiple custody events merely because a client retries after a timeout.

Use a database uniqueness constraint and ensure that the application returns the original operation result where appropriate.

## 6.5 Transactional outbox or durable recovery record

Consider implementing a transactional outbox or equivalent durable recovery mechanism in PostgreSQL.

The purpose is to record pending work in the same database transaction as the relevant custody state.

A recovery worker can then retry incomplete operations safely.

Do not introduce Amazon SQS solely for this experiment unless the existing design genuinely requires it.

## 6.6 Consistency auditor

Create a script such as:

```text
scripts/audit_consistency.py
```

It should compare:

1. PostgreSQL custody events.
2. S3 evidence objects and version identifiers.
3. Checkpoint records and object versions.
4. Merkle roots.
5. Signature records.
6. TSA token records.
7. Processing states.

It should identify:

- Missing evidence objects.
- Orphaned uploads.
- Events without expected checkpoints.
- Checkpoints without corresponding ledger state.
- Missing signatures.
- Sequence gaps.
- Incorrect object versions.
- Records stuck in pending states.

## 6.7 Measurements

Measure:

- Number of injected failures.
- Successful recovery count.
- Unrecovered failure count.
- Duplicate-event count.
- Inconsistent-state count.
- Recovery time.
- Number of manual interventions required.

Do not report a recovery success merely because the application restarted. Verify the resulting database, object storage, signatures and checkpoint state.

## 6.8 Deliverables

- Processing state model.
- Fault-injection tests.
- Idempotency implementation.
- Recovery mechanism.
- Consistency auditor.
- Recovery results table.

## 6.9 Manuscript integration

Add a short subsection or paragraph to the existing implementation/evaluation section.

Use one compact table showing:

- Injected failure
- Expected behavior
- Observed recovery
- Final custody consistency

**Estimated manuscript space:** Approximately half a page.

---

# 7. Workstream 4 — Independent Offline Verification

**Priority:** 4 — Very high  
**Primary objective:** Demonstrate that an examiner can independently verify an evidence package without depending on the original DARCA cloud application.

## 7.1 Why this matters

Independent verification is one of the most important properties of a forensic custody architecture.

The verifier should not need:

- AWS credentials.
- Access to the original ECS task.
- Access to the original PostgreSQL database.
- Access to the online signing service.
- Access to the original application runtime.

It should use the evidence package and its required verification material.

## 7.2 Expand verification coverage

Review the existing `verify_offline.py` implementation and map every protocol requirement to a verifier check.

Potential checks:

| Verification component | Required check |
|---|---|
| Original evidence | Recalculate and compare digest |
| Evidence chunks | Verify chunk hashes |
| Custody events | Validate sequence and previous-event links |
| Classical signature | Verify Ed25519 signature |
| PQC signature | Verify ML-DSA-65 signature |
| Key authorization | Validate public key against trusted registry |
| Key history | Validate rotation and revocation policy |
| Merkle tree | Recalculate root or validate proof |
| Epoch checkpoint | Verify checkpoint signature |
| Timestamp | Validate token, imprint and certificate chain |
| Manifest | Check required fields and artifact references |
| Object metadata | Validate version identifiers where available |

Only claim a check if the verifier actually implements it.

## 7.3 Three verification outcomes

Use differentiated outcomes:

### VALID

All required checks for the selected verification profile passed.

### INVALID

A required cryptographic or integrity check failed.

### INCOMPLETE

Required verification material is missing, unavailable, or insufficient to reach a valid conclusion.

A missing TSA token, for example, should not automatically be described as a failed digital signature. Report the timestamp result separately and apply the documented verification profile.

## 7.4 Portable evidence bundle

Formalize the existing bundle format or create a portable format compatible with the current implementation.

A possible structure:

```text
DARCA_EVIDENCE_BUNDLE/
├── manifest.json
├── evidence/
│   └── original_evidence.bin
├── custody/
│   ├── events.json
│   └── event_signatures.json
├── merkle/
│   ├── epoch_root.json
│   └── disclosure_proofs.json
├── trust/
│   ├── public_keys.json
│   ├── key_history.json
│   └── revocation_history.json
├── timestamps/
│   └── tsa_token.tsr
└── verification/
    └── verification_report.json
```

This is an illustrative layout. Reuse the existing DARCA package format if it already provides the same functionality.

## 7.5 Independent implementation consideration

Where practical, implement critical verification operations independently from the evidence-generation path.

If both the generator and verifier use the same flawed serialization or hashing implementation, they may agree with one another while both being wrong.

At minimum:

- Use published cryptographic test vectors.
- Test canonical serialization.
- Test malformed input.
- Test independent implementations of standard primitives where feasible.
- Document shared code and common-mode limitations.

## 7.6 Negative test vectors

Create reproducible bundles containing:

- Valid evidence.
- Modified evidence.
- Invalid signature.
- Altered Merkle proof.
- Missing public key.
- Invalid rotation manifest.
- Invalid or incomplete TSA material.
- Truncated manifest.
- Missing required artifact.

Another researcher should be able to execute the verifier against each bundle and observe the expected result.

## 7.7 Measurements

Report:

- Number of verification cases.
- Correct valid-package acceptance.
- Correct invalid-package rejection.
- Incomplete-package classification.
- Verification execution time.
- Verification dependencies.
- Whether AWS access was required.

## 7.8 Deliverables

- Expanded offline verifier.
- Verification profile definition.
- Portable evidence bundle documentation.
- Positive and negative test vectors.
- Verification result table.
- One-command reproduction instructions.

## 7.9 Manuscript integration

Strengthen the existing offline verification discussion.

Include a compact table of test package type, expected classification and observed classification.

**Estimated manuscript space:** Approximately half a page.

---

# 8. Workstream 5 — Merkle Scalability Benchmarking

**Priority:** 5 — High  
**Primary objective:** Quantitatively demonstrate the scalability and verification cost of DARCA's existing Merkle implementation.

## 8.1 Why this matters

The Merkle subsystem is a central part of selective disclosure and checkpoint verification.

A complexity statement alone is less persuasive than an experiment showing how the implementation behaves as the number of leaves increases.

This benchmark should evaluate the existing implementation rather than redesigning the Merkle protocol.

## 8.2 Dataset sizes

Use the following leaf counts:

- 100
- 1,000
- 10,000
- 100,000

If 100,000 leaves exceed practical memory or runtime limits, record that limitation and report the largest completed scale. Do not fabricate or extrapolate measured results.

Use deterministic generated inputs so the benchmark can be reproduced.

## 8.3 Measurements

For each tree size, measure:

1. Tree construction time.
2. Proof generation time.
3. Proof verification time.
4. Proof size in bytes.
5. Peak memory usage, where practical.

Also record:

- Hardware and operating system.
- Python/runtime version.
- Relevant library versions.
- Hash algorithm.
- Tree construction parameters.
- Number of repetitions.
- Warm-up policy.
- Whether timings include serialization and I/O.

## 8.4 Experimental method

Recommended procedure:

1. Generate deterministic leaf data.
2. Build the Merkle tree.
3. Select a fixed set of leaf indices for proof generation.
4. Generate proofs.
5. Verify every generated proof.
6. Record execution time and proof size.
7. Repeat the experiment.
8. Report median and spread, not only the best run.

Use the same machine and software environment for all scales.

## 8.5 Suggested result table

| Leaves | Build time | Proof generation | Verification | Proof size | Peak memory |
|---:|---:|---:|---:|---:|---:|
| 100 | To measure | To measure | To measure | To measure | To measure |
| 1,000 | To measure | To measure | To measure | To measure | To measure |
| 10,000 | To measure | To measure | To measure | To measure | To measure |
| 100,000 | To measure | To measure | To measure | To measure | To measure |

Do not fill this table with estimates. Populate it only with measured results.

## 8.6 Visualization

Prefer one clear graph:

- X-axis: number of leaves.
- Y-axis: execution time.
- Separate series for construction, proof generation, and verification.

If the scales differ substantially, use separate plots or a clearly justified logarithmic axis.

A second graph for proof size is optional. Do not add visualizations that merely repeat the same information.

## 8.7 Deliverables

- Deterministic benchmark generator.
- Benchmark script.
- Raw measurement CSV or JSON.
- Environment information.
- Summary table.
- One useful graph.

## 8.8 Manuscript integration

Use the existing performance evaluation section.

Add a compact table and one graph if the result is sufficiently informative.

**Estimated manuscript space:** Approximately half a page.

---

# 9. Manuscript Integration Strategy

The paper should not acquire five large new sections.

Integrate the results into the existing architecture, security, implementation, and evaluation sections.

## 9.1 Recommended placement

| Improvement | Existing manuscript location |
|---|---|
| Adversarial integrity tests | Security evaluation / experimental evaluation |
| Key lifecycle and revocation | Cryptographic architecture / threat model |
| Crash recovery | System implementation / reliability evaluation |
| Offline verification | Offline verification section |
| Merkle scalability | Performance evaluation |

Preserve the current manuscript's organization unless a structural issue makes a small change necessary.

## 9.2 Page budget

The following is a planning allocation, not a requirement to use every available line.

| Addition | Approximate space |
|---|---:|
| Adversarial test results | 0.4 page |
| Key lifecycle results | 0.3 page |
| Crash recovery results | 0.4 page |
| Offline verification results | 0.3 page |
| Merkle benchmark | 0.4 page |
| Short integrated discussion | 0.2 page |
| **Total** | **2.0 pages** |

The actual layout may change after tables, figures and references are formatted.

## 9.3 What should be removed or compressed if necessary

If the paper exceeds the target length, do not simply shrink fonts or margins.

Instead, review:

- Repeated explanations of the same architecture component.
- Long implementation descriptions that do not support a research claim.
- Repeated cryptographic background.
- Redundant figure captions.
- Tables that repeat prose.
- Claims already demonstrated by a more informative experiment.
- Excessively detailed cloud configuration descriptions.

Keep the threat model, protocol details, experimental methodology, limitations and essential reproducibility information.

## 9.4 Avoid unsupported claims

Do not use terms such as:

- Unbreakable.
- Fully secure.
- Tamper-proof under all conditions.
- Guaranteed forensic admissibility.
- Complete protection against insider attacks.
- Independently audited.

Use precise statements tied to tested conditions.

For example:

> DARCA detected all tested evidence-byte modification and checkpoint-signature substitution cases under the evaluated verification configuration.

This is preferable to:

> DARCA is completely tamper-proof.

---

# 10. AWS and Cost Management Plan

The AWS environment is a constraint, so the experiments should be divided into local and cloud-dependent categories.

## 10.1 Run locally

| Experiment | Recommended environment |
|---|---|
| Adversarial integrity tests | Local Python environment |
| Key rotation and revocation | Local test keys |
| Merkle scalability | Local benchmark machine |
| Offline verification | Offline test environment |
| Database append-only tests | Local PostgreSQL |
| Crash recovery logic | Local services and fault injection |
| CI tests | GitHub Actions, within available limits |

## 10.2 Use AWS selectively

| AWS component | Use only when testing |
|---|---|
| S3 Object Lock | Actual retention and deletion behavior |
| AWS KMS | Actual key-service integration |
| RDS PostgreSQL | Cloud database configuration and permissions |
| ECS Fargate | Deployment and task-restart behavior |
| IAM | Actual role and permission enforcement |

## 10.3 Avoid adding infrastructure

Do not add the following just for this enhancement plan:

- CloudHSM.
- Additional RDS instances.
- Additional ECS services that run continuously.
- OpenSearch.
- Cross-region replication.
- Paid SIEM infrastructure.
- Additional load balancers.
- Unnecessary managed queues.

An additional service is justified only if the research question genuinely requires it and the cost is understood.

## 10.4 Cost safeguards

Before each AWS experiment:

1. Check the current account's Free Tier or credit eligibility.
2. Estimate the resources and duration.
3. Check whether the experiment creates billable storage or requests.
4. Use dedicated test objects and test data.
5. Avoid testing destructive operations on real evidence.
6. Stop or delete temporary resources after testing.
7. Review billing and Cost Explorer afterward.

Remember that stopping an ECS task does not necessarily eliminate charges from associated storage, load balancers, public IPs, or other services.

---

# 11. Repository and Reproducibility Deliverables

These improvements are valuable, but they do not all need to appear in the manuscript.

## 11.1 Suggested test organization

```text
tests/
├── unit/
├── integration/
├── adversarial/
├── key_lifecycle/
├── recovery/
├── offline_verification/
└── merkle/
```

Adapt the layout to the existing repository.

## 11.2 Suggested benchmark organization

```text
benchmarks/
├── adversarial/
│   ├── run.py
│   └── results/
├── key_lifecycle/
│   ├── run.py
│   └── results/
├── recovery/
│   ├── run.py
│   └── results/
├── offline_verification/
│   ├── run.py
│   └── test_vectors/
└── merkle/
    ├── run.py
    ├── results/
    └── plot.py
```

## 11.3 Reproduction commands

Provide separate commands for each experiment.

Examples:

```bash
python -m pytest tests/adversarial/
python -m pytest tests/key_lifecycle/
python -m pytest tests/recovery/
python -m pytest tests/offline_verification/
python benchmarks/merkle/run.py
```

Use the actual commands supported by the repository.

## 11.4 Record experimental metadata

Every result should record:

- DARCA commit or release identifier.
- Experiment identifier.
- Date of execution.
- Operating system.
- Runtime version.
- Dependency versions.
- Configuration hash.
- Dataset or test-vector identifier.
- Random seed, where applicable.
- Raw output location.

Do not publish private keys, AWS credentials, personal information, real case evidence, or sensitive deployment configuration.

## 11.5 Align repository and manuscript

Before submission, verify that:

- The repository name and project terminology match the manuscript.
- The README describes the actual implemented system.
- The architecture diagram matches the actual deployment.
- Claimed algorithms match the implementation.
- Reported benchmark values can be regenerated.
- The offline verifier works using the documented instructions.
- Limitations are stated consistently in the manuscript and repository.

---

# 12. Implementation Schedule

The schedule below is a suggested order, not a fixed deadline. Actual time depends on the state of the current codebase and the number of defects uncovered.

## Phase 0 — Baseline and freeze

**Objective:** Preserve the current submission candidate.

Tasks:

- [ ] Archive the current 26-page manuscript.
- [ ] Tag the current repository state.
- [ ] Record the current experimental results.
- [ ] Record existing test coverage.
- [ ] Verify that the current implementation runs.
- [ ] Create a separate enhancement branch.
- [ ] Record current AWS resource configuration and cost exposure.

**Exit condition:** The original submission candidate can be restored exactly.

## Phase 1 — Adversarial testing

Tasks:

- [ ] Implement evidence modification tests.
- [ ] Implement event modification tests.
- [ ] Implement event deletion and reordering tests.
- [ ] Implement Merkle tampering tests.
- [ ] Implement signature substitution tests.
- [ ] Implement checkpoint tampering tests.
- [ ] Implement timestamp and disclosure tests.
- [ ] Run valid-package false-rejection tests.
- [ ] Generate structured results.

**Exit condition:** The tested attack classes and observed outcomes are reproducible.

## Phase 2 — Key lifecycle

Tasks:

- [ ] Review current key storage and authorization.
- [ ] Define key identifiers and registry schema.
- [ ] Define lifecycle states.
- [ ] Implement rotation manifest.
- [ ] Implement revocation history.
- [ ] Implement historical verification policy.
- [ ] Add compromised-key tests.
- [ ] Test old and new key verification.

**Exit condition:** Rotation and revocation behavior is documented and tested.

## Phase 3 — Recovery and consistency

Tasks:

- [ ] Map the current evidence-processing sequence.
- [ ] Define processing states.
- [ ] Add idempotency.
- [ ] Simulate S3 failure.
- [ ] Simulate database failure.
- [ ] Simulate signing failure.
- [ ] Simulate checkpoint failure.
- [ ] Simulate TSA unavailability.
- [ ] Test task-restart recovery.
- [ ] Implement consistency auditing.

**Exit condition:** Partial failures result in explicit and recoverable states, with no silent false success.

## Phase 4 — Offline verification

Tasks:

- [ ] Map protocol requirements to verifier checks.
- [ ] Implement missing checks.
- [ ] Add key-history verification.
- [ ] Add timestamp verification where supported.
- [ ] Define VALID, INVALID and INCOMPLETE outcomes.
- [ ] Create positive test bundles.
- [ ] Create negative test bundles.
- [ ] Verify without AWS credentials.
- [ ] Document reproduction commands.

**Exit condition:** Independent verification works for the documented verification profile.

## Phase 5 — Merkle benchmarking

Tasks:

- [ ] Generate deterministic leaf data.
- [ ] Benchmark 100 leaves.
- [ ] Benchmark 1,000 leaves.
- [ ] Benchmark 10,000 leaves.
- [ ] Attempt 100,000 leaves.
- [ ] Record construction time.
- [ ] Record proof generation time.
- [ ] Record proof verification time.
- [ ] Record proof size.
- [ ] Record memory usage.
- [ ] Generate the final graph.

**Exit condition:** The benchmark is reproducible and its raw measurements are preserved.

## Phase 6 — Manuscript update

Tasks:

- [ ] Identify the existing sections where results belong.
- [ ] Select only the strongest experimental results.
- [ ] Add concise tables.
- [ ] Add one Merkle performance graph if useful.
- [ ] Update the security discussion.
- [ ] Update limitations.
- [ ] Verify every numerical claim against raw results.
- [ ] Check figure and table references.
- [ ] Check the final page count.
- [ ] Recheck the PDF rather than only the source document.

**Exit condition:** The updated manuscript remains focused and is approximately 27–28 pages.

---

# 13. Final Submission Readiness Checklist

## 13.1 Scientific and experimental validity

- [ ] Every new claim has a corresponding experiment.
- [ ] Experimental inputs are documented.
- [ ] Expected and observed outcomes are distinguished.
- [ ] Failed tests are reported honestly.
- [ ] Raw results are retained.
- [ ] Benchmark methodology is reproducible.
- [ ] Limitations are acknowledged.
- [ ] No result is inferred from an unexecuted test.

## 13.2 Cryptographic correctness

- [ ] Algorithm identifiers are explicit.
- [ ] Key identifiers are unambiguous.
- [ ] Rotation history is verifiable.
- [ ] Revocation policy is documented.
- [ ] Historical verification behavior is tested.
- [ ] Canonical serialization is specified.
- [ ] Signature verification uses the correct public key.
- [ ] Checkpoint and Merkle verification are consistent.

## 13.3 Custody reliability

- [ ] Duplicate submissions are handled.
- [ ] Partial uploads are handled.
- [ ] Database and S3 inconsistencies are detectable.
- [ ] Checkpoint failures are visible.
- [ ] TSA unavailability is represented accurately.
- [ ] Recovery is repeatable.
- [ ] The system never reports a partially completed operation as fully anchored.

## 13.4 Offline verification

- [ ] Verification works without AWS credentials.
- [ ] Valid bundles are accepted.
- [ ] Invalid bundles are rejected.
- [ ] Incomplete bundles are differentiated.
- [ ] Key history is included where required.
- [ ] Test vectors are published.
- [ ] The verifier's dependencies are documented.

## 13.5 Manuscript quality

- [ ] The contribution remains custody-first.
- [ ] The paper does not become a detector benchmark paper.
- [ ] No new architecture component is claimed without implementation evidence.
- [ ] Figures match the actual system.
- [ ] Tables match the raw results.
- [ ] The threat model matches the implemented controls.
- [ ] The limitations match the actual validation scope.
- [ ] The final PDF is checked.
- [ ] The journal's current submission requirements are checked.

---

# 14. Explicitly Out of Scope for This Submission Enhancement

The following ideas should not be allowed to expand the current manuscript unless a genuine gap makes one essential.

| Proposed addition | Decision | Reason |
|---|---|---|
| New image-forgery detector architecture | Defer | Risks changing the paper's focus |
| Large detector ablation benchmark | Defer | Not central to custody contribution |
| New forensic file modalities | Defer | Requires separate validation |
| Full cross-region AWS deployment | Defer | Adds cost and infrastructure complexity |
| CloudHSM integration | Defer | Not required for the planned experiments |
| Independent external penetration test | Defer | Valuable for production assurance, not a prerequisite for this focused revision |
| Large new cryptographic algorithm comparison | Defer | Existing hybrid design should be evaluated rather than broadened |
| Extensive new architecture diagrams | Avoid | Adds length without necessarily adding evidence |
| New paid monitoring stack | Avoid | Not needed for the planned local experiments |

---

# 15. Final Strategic Recommendation

The central objective is to make DARCA more defensible, not merely more elaborate.

The five recommended improvements have a direct relationship to the existing contribution:

1. **Adversarial integrity testing** demonstrates how custody tampering is detected.
2. **Key lifecycle and revocation** strengthens the long-term cryptographic trust model.
3. **Crash recovery** demonstrates reliability across distributed storage and processing operations.
4. **Offline verification** strengthens independent forensic examination.
5. **Merkle scalability benchmarking** provides quantitative evidence for the selective-disclosure infrastructure.

The first four are the strongest priorities if implementation time is limited. Merkle benchmarking is a relatively contained additional experiment and should be completed if the existing implementation is stable.

Keep the current 26-page manuscript as the baseline. Implement the improvements in a separate branch, preserve all raw experimental results, and revise the manuscript only after the results have been validated.

The preferred final manuscript length is approximately 27 pages, with 28 pages as the planning ceiling for this enhancement exercise. This is not a substitute for checking the journal's current formal requirements.

**A focused paper with reproducible experimental evidence is preferable to a longer paper with more features but insufficient validation.**

---

# 16. Immediate Next Actions

Start in this order:

1. Freeze the current manuscript and repository baseline.
2. Inspect the existing implementation of the event chain, Merkle tree, signatures, checkpoints and offline verifier.
3. Build the adversarial test suite around the actual implementation.
4. Fix any failures or document unsupported attack classes.
5. Implement and test key rotation and revocation.
6. Implement controlled failure and recovery tests.
7. Complete offline verification coverage.
8. Run Merkle benchmarks.
9. Select the strongest results for the manuscript.
10. Perform a final consistency review of the paper, PDF, code and repository.

**Do not start by rewriting the architecture or adding AWS services. Start by testing the system you already have.**
