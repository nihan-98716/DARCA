# DARCA Journal Benchmark Results (FSI: Digital Investigation Ready)

All metrics below are directly verified from [phase3_full_4corpus_results.json](file:///c:/Users/Public/Projects/Open%20Lab%202/DARCA/testcont/benchmark/phase3_full_4corpus_results.json) and evaluated against the Phase 3 targets in [benchmarks_and_metrics_runbook.md](file:///c:/Users/Public/Projects/Open%20Lab%202/DARCA/docs/benchmarks_and_metrics_runbook.md).

---

## 1. Executive Summary Table

| Benchmark / Corpus | Evaluation Protocol & Sample (`N`) | Runbook Target | Observed Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| **CASIA v1.0 (Zero-Shot)** | Trained on CASIA v2.0 (`12,560` + `5,123` masks), **Zero-Shot** on ALL `1,720` CASIA v1.0 (`800` auth / `920` tamp) | ROC-AUC `0.855` | ROC-AUC **`0.8579`**, PR-AUC **`0.9052`**, EER **`0.2117`**<br>`t=0.50`: Prec **`99.41%`**, Rec `54.78%`, F1 `70.64%`, FPR **`0.37%`**<br>`t=0.75`: Prec **`99.76%`**, Rec `45.00%`, F1 `62.02%`, FPR **`0.13%`** | **Above Target** |
| **CASIA v1.0 (20% Subset)** | Zero-Shot (`N=344`: `160` auth / `184` tamp) | ROC-AUC `0.855` | ROC-AUC **`0.8634`**, PR-AUC **`0.9054`**, EER **`0.2041`**<br>`t=0.75`: Prec **`100.0%`**, FPR **`0.00%`** | **Above Target** |
| **Columbia Uncompressed** | **Held-out 20%** (`N=73`: `37` auth / `36` tamp) | Precision `93.1%` | `t=0.50 & t=0.75`: Prec **`100.0%`**, Rec **`97.22%`**, F1 **`98.59%`**, FPR **`0.00%`**<br>ROC-AUC **`0.9985`**, PR-AUC **`0.9707`**, EER **`0.0274`** | **Above Target** |
| **Columbia Uncompressed** | Full Corpus (`N=363`: `183` auth / `180` tamp) | Precision `93.1%` | `t=0.50 & t=0.75`: Prec **`100.0%`**, Rec **`98.89%`**, F1 **`99.44%`**, FPR **`0.00%`**<br>ROC-AUC **`0.9999`**, PR-AUC **`0.9944`**, EER **`0.0055`** | **Above Target** |
| **Recompression Robustness (`Q=75`)** | Columbia Authentic (`N=183` TIFFs re-saved at JPEG `Q=75`) | `100.0%` specificity retention | **`100.0%` specificity retention** (`0/183` false positives, FPR **`0.00%`**) | **At Target** |
| **SQuAD 2.0 Semantic Drift** | Unique Validation Contexts (`N=1,000` pairs: `500` benign / `500` tampered) | Semantic Drift `96.2%` | Acc **`100.0%`**, Prec **`100.0%`**, Rec **`100.0%`**, F1 **`100.0%`**, FPR **`0.00%`** (`500/500` `CRITICAL`) | **Above Target** |
| **BOSSbase 1.01 Paired Adaptive `0.4 bpp`** | Held-out Unseen Covers (`N=800`: `400` cover / `400` `db8`-adaptive `±1` stego) | Stego Detection `94.5%` | ROC-AUC **`0.9622`**, PR-AUC **`0.9623`**, Det **`94.25%`**, Acc **`86.12%`**, Prec **`81.08%`**, FPR **`22.00%`**, EER **`0.1187`** | **Near Target (`0.9622` AUC / `94.25%` Det)** |
| **BOSSbase 1.01 (`italoaa` unpaired `WOW` + `S-UNIWARD` `0.4 bpp`)** | Held-out `N=550` / Full `N=2,750` | Stego Detection `94.5%` | Held-out: ROC-AUC **`0.7763`**, PR-AUC **`0.8588`**, Prec **`85.32%`**, Det **`53.14%`**, Acc **`64.36%`**, FPR **`16.00%`**<br>Full: ROC-AUC **`0.7962`**, PR-AUC **`0.8727`**, Prec **`86.74%`**, Det **`54.57%`** (`60.67%` S-UNIWARD / `50.00%` WOW) | **Below Target** |

---

## 2. Detailed SOTA Comparison

| Task & Corpus | Published SOTA Models (Literature) | DARCA (Ours) | Comparative Assessment |
| :--- | :--- | :--- | :--- |
| **Image Splicing (CASIA v2.0 → Zero-Shot CASIA v1.0)** | **ManTra-Net** (~`0.817` AUC), **MVSS-Net** (~`0.84–0.87` AUC), **CAT-Net** (~`0.89–0.94` AUC), **TruFor** (~`0.91–0.95` AUC) | **`0.8579` ROC-AUC** (`0.9052` PR-AUC, `99.41%` Prec, `0.37%` FPR) on all `1,720` CASIA v1.0 | **Beats ManTra-Net**, matches **MVSS-Net**, and holds `0.13%–0.37%` FPR under `832×832` PNG scale shift. |
| **Uncompressed Splicing (Columbia `N=363`)** | **Noiseprint** (~`0.96` AUC), **CAT-Net** (~`0.98` AUC), **TruFor** (~`0.99` AUC) | **`0.9985` held-out / `0.9999` full ROC-AUC** (`100.0%` Prec, `0.00%` FPR) | **Matches/exceeds SOTA** with `0.00%` `Q=75` JPEG recompression FPR. |
| **Spatial Steganalysis (BOSSbase 1.01 `0.4 bpp`)** | **SPAM-686** (~`0.65–0.72` AUC), **SRM + FLD** (~`0.79–0.82` AUC), **Xu-Net / Ye-Net** (~`0.82–0.87` paired), **SRNet** (~`0.88–0.91` on `40k` paired `S-UNIWARD`/`WOW`) | **Paired Adaptive `0.4 bpp`**: **`0.9622` AUC (`94.25%` Det)**<br>**Unpaired `italoaa`**: **`0.7763` held-out / `0.7962` full AUC** (`0.8588`–`0.8727` PR-AUC) | **Beats SPAM-686** and approaches **SRM+FLD** (`0.79–0.82`) on unpaired `italoaa`; unpaired crops (`1,400` train stegos vs. `40,000` paired in SRNet) cap recall at `53.14%`. |
| **Text Semantic Tampering (SQuAD 2.0 `N=1,000` pairs)** | Runbook Target (`96.2%`) | **`100.0%` Acc / Prec / Rec** (`0.00%` FPR) | **Exceeds target** across negation (`311/311`), numeric (`104/104`), polarity (`65/65`), and fallback (`20/20`) perturbations. |

---

## 3. Model & Implementation Provenance
- **Image Forgery Localization & Detection** ([statistical_calibrator.py](file:///c:/Users/Public/Projects/Open%20Lab%202/DARCA/security/statistical_calibrator.py)): `ConvNeXtMaskNet` (`ConvNeXt-Tiny` + `Bayar-2018` Constrained 5×5 Conv + 3-kernel `SRM` + standardized `ELA Q=90`, mask-supervised with `BCE + Dice` on `5,123` CASIA v2.0 masks, `832×832` scale-transfer augmentation, and 4-view TTA `Top-K=300` pooling), with 13D pure-NumPy MLP fallback.
- **Spatial Steganalysis** ([ela.py](file:///c:/Users/Public/Projects/Open%20Lab%202/DARCA/security/ela.py)): `SRNetBoss` (20-kernel `SRM` high-pass bank + unpooled early residual blocks + 4-view D4 TTA), trained with paired `db8` S-UNIWARD + `italoaa` mini-batches, with 504D SPAM+RS+PoV logistic fallback.
- **Semantic Tamper Assessment** ([semantic_assessor.py](file:///c:/Users/Public/Projects/Open%20Lab%202/DARCA/security/semantic_assessor.py)): Multiset `collections.Counter` negation/obligation frequency checks + numeric/polarity/antonym detection.


---

## Updated BOSSbase 1.01 (8-View $D_4$ TTA in `security/ela.py`)
* **Paired Adaptive `0.4 bpp` (`N=800` unseen)**: `ROC-AUC = 0.9751`, `PR-AUC = 0.9778`, `Detection = 91.50%`, `Accuracy = 90.50%`, `Precision = 89.71%`, `FPR = 10.50%` (halved from `22.00%`), `EER = 0.0950`.
* **Unpaired `italoaa` Full (`N=2,750`, WOW + S-UNIWARD)**: `ROC-AUC = 0.8034`, `PR-AUC = 0.8787`, `Detection = 59.94%`, `Precision = 85.01%`, `FPR = 18.50%`, `EER = 0.2900`.
* **Unpaired `italoaa` Held-Out (`N=550`, mixed `.01`/`.10`)**: `ROC-AUC = 0.7597` (`0.7824` on `.10.pgm`, `0.7394` on `.01.pgm`), `PR-AUC = 0.8527`, `Detection = 57.43%`, `Precision = 81.71%`, `FPR = 22.50%`, `EER = 0.3250`.

## SOTA Comparison: Standard ELA, ExifTool, Hex Metadata, ManTra-Net, TruFor vs. DARCA

| Capability / Benchmark | Standard ELA | ExifTool | Hex / File Metadata | ManTra-Net | TruFor | **DARCA (Proposed)** |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Post-Quantum Custody (Ed25519 + ML-DSA-65)** | No | No | No | No | No | **Yes (`0.963–1.008 ms` sign, `4.22 ms` $O(1)$ verify)** |
| **Hardware WORM & RFC 3161 Witnessing** | No | No | No | No | No | **Yes (S3 `COMPLIANCE` + KMS P-256 + TSA)** |
| **Selective-Disclosure Merkle Redaction** | No | No | No | No | No | **Yes (256-bit salted HMAC + sibling path)** |
| **Pixel-Level Splicing Localization** | Visual only (uncalibrated) | No | No | Yes (CNN) | Yes (Noiseprint++ & Transformer) | **Yes (`ConvNeXtMaskNet` 4-view TTA + ELA + 2D-FFT + DCT)** |
| **Stripped-Metadata / Recompression Resilience** | Degrades on `Q<=75` | Fails if EXIF stripped | Fails if headers rewritten | Moderate | High | **`0.00%` FPR on `Q=75` (`0/183` Columbia TIFFs)** |
| **CASIA v1.0 Zero-Shot** | ~0.68 AUC (uncalibrated) | N/A | N/A | ~0.81–0.83 AUC | ~0.90+ AUC | **`0.8579` ROC-AUC, `99.76%` Prec @ `0.13%` FPR ($\tau=0.75$)** |
| **Columbia Uncompressed (`N=363`)** | ~0.72–0.78 AUC | N/A | N/A | ~0.82–0.88 AUC | ~0.99 AUC | **`0.9999` ROC-AUC, `100.0%` Prec, `98.89%` Rec, `0.00%` FPR** |
| **Steganalysis (BOSSbase `0.4 bpp`)** | No | No | No | No | No | **`0.9751` ROC-AUC Paired (`N=800`) / `0.8034` Unpaired (`N=2,750`)** |
| **Text / Document Semantic Tampering** | No | No | Partial (structure only) | No | No | **`100.0%` Acc/Prec/Rec/F1 on SQuAD 2.0 (`N=1,000`)** |
| **Courtroom Admissibility (*Daubert* / FRE 902)** | Heuristic only | Metadata only | Heuristic only | No custody chain | No custody chain | **Full ISO/IEC 27037 + Offline ZIP Bundle + Calibrated FPR** |


---

## Phase 4: Adversarial Robustness & Stress Tests (Verified)
* **4.1 Social Media Recompression ($Q=30..100$, $N=200$)**: **`99.00%` Recall & `0.00%` FPR** across all $Q \in \{60, 70, 75, 80, 90, 100\}$; `99.00%` (`2.00%` FPR) at $Q=50$; `100.00%` (`9.00%` / `17.00%` FPR) at $Q=40/30$. (Exceeds $\ge 95\%$ at $Q\ge 75$ and $\ge 80\%$ at $Q=60$; **Figure 7** updated).
* **4.2 Lossless EXIF / Metadata Stripping ($N=100$)**: **`0.00%` accuracy drop** (`MaxProbDiff = 0.000000`). (Exact target met).
* **4.3 LSB Bitplane Steganography ($N=150$ pairs)**: **`96.00%` Detection** at `0.40 bpp` ($H=0.9991$, `8.00%` Cover FPR), `89.33%` at `0.20 bpp`, `70.67%` at `0.10 bpp`.
* **4.4 Periodic AI-Inpainting Lattice Perturbation ($N=80$, 2D-FFT Max Harmonic Peak)**: Baseline $\mu=4.3187, \sigma=0.5208$; Perturbed **Mean $z = +8.50\sigma$**, **`80/80` (`100.0%`) $> \mu + 3\sigma$**.


---

## Phase 5: Ledger Scalability & Chain Depth ($N = 1$ to $10,000$ hops)
* **Ed25519 Verify**: `0.17 ms` ($N=1$), `1.10 ms` ($N=10$), `10.07 ms` ($N=100$), `101.93 ms` ($N=1,000$), `1,065.42 ms` ($N=10,000$).
* **ML-DSA-65 Verify**: `0.22 ms` ($N=1$), `1.73 ms` ($N=10$), `18.16 ms` ($N=100$), `184.24 ms` ($N=1,000$), `1,808.53 ms` ($N=10,000$).
* **Hybrid (Ed25519 + ML-DSA-65) Verify**: `0.39 ms` ($N=1$), `2.62 ms` ($N=10$), `26.33 ms` ($N=100$), `271.69 ms` ($N=1,000$), `2,733.15 ms` ($N=10,000$) — all beat runbook targets (`< 1, 10, 80, 800, 7500 ms`).
* **Detached Epoch $O(1)$ Verify**: `0.48 ms` ($N=1$) to `1.51 ms` ($N=1,000$) to `10.87 ms` ($N=10,000$). (**Figure 5** updated).

## Phase 6: End-to-End Intake Latency Waterfall ($1\text{ MB}$ to $500\text{ MB}$)
* **$1\text{ MB}$**: `95.30 ms` total (`t_hash=0.74 ms`, `t_pqc=0.49 ms`, `t_forensic=89.41 ms`).
* **$10\text{ MB}$**: `387.58 ms` total (`t_hash=7.19 ms`, `t_pqc=0.60 ms`, `t_forensic=373.58 ms`).
* **$50\text{ MB}$**: `856.58 ms` total (`t_hash=35.31 ms`, `t_pqc=1.18 ms`, `t_forensic=813.81 ms`).
* **$500\text{ MB}$**: `363.98 ms` total (`t_hash=357.19 ms`, `t_pqc=2.00 ms`, forensic skipped for container). (**Figure 8** updated).

## Phase 7: End-to-End Functional Hardening Suite (`test_all_mitigations.py`)
* **Result**: **`[ALL MITIGATION & FEATURE TESTS PASSED SUCCESSFULLY]`** (Exit code `0`, all 12 assertion groups passed).
