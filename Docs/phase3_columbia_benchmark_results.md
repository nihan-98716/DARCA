# DARCA Phase 3: Real Public Corpus Benchmark Results (Columbia Uncompressed)

**Executed**: `2026-12-01 13:46 IST`  
**Dataset**: Columbia Uncompressed Image Splicing Detection Evaluation Dataset (`ThaneJoss/Columbia`, `363` images: `183` authentic, `180` tampered)  
**Local Path**: `C:\datasets\columbia\authentic` & `C:\datasets\columbia\tampered`  
**Raw JSON Output**: `testcont/benchmark/journal_benchmark_results.json`

---

## Measured Results vs. Phase 3 Runbook Targets

| Metric | Measured (Columbia Uncompressed) | Runbook Target | Assessment |
| :--- | :---: | :---: | :--- |
| **Total Samples** | `363` (`183` auth / `180` spliced) | `363` | Complete |
| **ROC-AUC** | `0.4005` | $\ge 0.85$ | **Below target** |
| **PR-AUC** | `0.4309` | $\ge 0.70$ | **Below target** |
| **EER** | `0.5807` | $\le 0.18$ | **Below target** |
| **$\tau = 0.50$ Precision / Recall / FPR / F1** | `49.06%` / `87.22%` / `89.07%` / `0.6280` | `≥ 70%` / `≥ 80%` / `≤ 25%` / `≥ 0.60` | High FPR (`89.07%`) |
| **$\tau = 0.75$ Precision / Recall / FPR / F1** | `49.10%` / `75.56%` / `77.05%` / `0.5952` | `≥ 90%` / `≥ 65%` / `≤ 9%` / `≥ 0.65` | High FPR (`77.05%`) |
| **$\tau = 0.90$ Precision / Recall / FPR / F1** | `46.69%` / `62.78%` / `70.49%` / `0.5355` | `93.1%–100%` / `≥ 35%` / `0.0%` | High FPR (`70.49%`) |

---

## Diagnostic Feature Comparison (Domain Shift)

| Class (40-sample diagnostic) | `z_max` | `mu_residual` | `sigma_residual` | `n_harmonic_spikes` | `delta_ela_variance` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Authentic (Columbia)** | `11.843 ± 4.445` | `0.000` | `0.763 ± 0.046` | `36.45 ± 49.67` | `0.146 ± 0.135` |
| **Tampered (Columbia)** | `12.887 ± 2.980` | `0.000` | `0.768 ± 0.049` | `21.70 ± 25.65` | `0.261 ± 0.078` |

### Root Causes of Gap
1. **Synthetic-to-Real Domain Shift**: `calibrator_model.json` was trained on synthetic 128×128 sine-wave images (`z_max ~ 3.0`), whereas real high-resolution camera photographs (`757×568` to `1152×768`) naturally exhibit `z_max ~ 11.8–12.9` and `36.45` FFT spikes, saturating the logistic classifier (`FPR = 89.07%`).
2. **Uncompressed Splicing Physics**: Columbia Uncompressed images are raw/uncompressed prior to splicing, so JPEG recompression signals (`delta_ela_variance`: `0.261` vs `0.146`) are weak compared to JPEG-recompressed corpora (like CASIA v2.0), and local smoothing in spliced regions actually *reduces* `n_harmonic_spikes` (`21.70` vs `36.45`).
