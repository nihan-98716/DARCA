# DARCA Real-World CASIA Calibration & Held-Out Cross-Check Results

**Executed**: `2026-12-01 14:06 IST`  
**Training Corpus**: `ThaneJoss/CASIAv1` (`casia_0.parquet` + `casia_5.parquet`, 50/50 balanced: `128` authentic, `128` tampered)  
**Cross-Check Corpus**: Columbia Uncompressed (`363` images: `183` authentic, `180` tampered) + Phase 2 Adversarial Suite (`140` images)  
**Persisted Model**: `security/calibrator_model.json`  
**Raw JSON Outputs**:
- `testcont/benchmark/columbia_crosscheck_results.json`
- `testcont/benchmark/adversarial_after_real_train.json`

---

## 1. CASIA 5-Fold Cross-Validation (`N = 256` balanced)

* **Extracted Feature Means**:
  * Authentic: `[z_max=6.780, mu=0.000, sigma=0.945, spikes=10.609, delta_ela=0.098]`
  * Tampered: `[z_max=8.056, mu=0.000, sigma=0.929, spikes=24.764, delta_ela=0.179]`
* **Learned Weights**: `[0.361646, -0.0, -0.455675, 0.169362, 1.398555]`
* **ROC-AUC**: `0.7697`
* **Thresholds**:
  * $\tau = 0.50$: Precision `69.49%`, Recall `64.06%`, FPR `28.12%`, F1 `0.6667`
  * $\tau = 0.75$: Precision `86.67%`, Recall `30.47%`, **FPR `4.69%`**, F1 `0.4509`
  * $\tau = 0.90$: Precision **`93.33%`**, Recall `10.94%`, **FPR `0.78%`**, F1 `0.1958`

---

## 2. Held-Out Cross-Check: Columbia Uncompressed (`N = 363`)

| Metric | Before (Synthetic-Trained) | After (CASIA-Trained) | Delta |
| :--- | :---: | :---: | :---: |
| **ROC-AUC** | `0.4005` | **`0.6225`** | `+0.2220` |
| **PR-AUC** | `0.4309` | **`0.5258`** | `+0.0949` |
| **EER** | `0.5807` | **`0.3519`** | `-0.2288` |

---

## 3. Phase 2 Adversarial Robustness Suite (`N = 140`)

* **ROC-AUC**: `0.8160` | **PR-AUC**: `0.8617` | **EER**: `0.3146`
* **Recompressed Splicing Recall ($\tau=0.50$)**: `100.0%` (`1.0`)
* **AI Lattice Perturbation Recall ($\tau=0.50$)**: `100.0%` (`1.0`)
* **Courtroom Threshold ($\tau=0.90$)**: Precision `100.0%`, FPR `0.00%`, Recall `50.0%`, F1 `0.6667`
