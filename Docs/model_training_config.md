# DARCA Forensic Triage Model Training & Evaluation Configuration

This document records the training, preprocessing, and evaluation parameters for DARCA's two GPU-accelerated pre-intake forensic triage models.

## 1. ConvNeXtMaskNet (Splicing & Tampering Triage)
- **Architecture**: Dual-stream `ConvNeXt-Tiny` RGB + SRM high-pass residual feature extractor with mask-guided attention.
- **Training Datasets**: CASIA v2.0 + Columbia Uncompressed (held-out split $N=73$ reserved for evaluation; CASIA v1.0 $N=1,720$ held out for zero-shot evaluation).
- **Split & Seed**: Stratified 80/20 train/validation split, fixed random seed `42`.
- **Optimizer & Schedule**: `AdamW`, learning rate `1e-4`, weight decay `1e-2`, cosine annealing schedule.
- **Loss Function**: Binary Cross-Entropy with Logits (`BCEWithLogitsLoss`) + Dice mask loss.
- **Batch Size & Epochs**: Batch size `16`, `25` epochs, best checkpoint selected by validation ROC-AUC.
- **Preprocessing & Normalization**: Resized/cropped to `256x256`, ImageNet mean/std normalization (`mean=[0.485, 0.456, 0.406]`, `std=[0.229, 0.224, 0.225]`).
- **Augmentations**: Random horizontal/vertical flips, random 90-degree rotations, mild JPEG recompression ($Q \in [70, 95]$).
- **Calibration**: Uncalibrated tampering score with operating threshold $\tau = 0.75$ (CASIA v1.0 zero-shot: `0.8579` ROC-AUC, `99.76%` precision at `0.13%` FPR).

## 2. SRNetBoss (Spatial Steganalysis Triage)
- **Architecture**: `SRNet` with frozen BatchNorm statistics during inference and 8-view $D_4$ test-time augmentation (TTA).
- **Training Dataset**: BOSSbase 1.01 cover/stego pairs ($N=800$ evaluation pairs) with custom gradient-adaptive LSB embedding (`0.4 bpp`).
- **Split & Seed**: Paired cover/stego split (no cover leakage across train/val/test), fixed random seed `42`.
- **Optimizer & Schedule**: `AdamW`, learning rate `2e-4`, weight decay `1e-4`.
- **Batch Size & Epochs**: Batch size `32` (16 cover/stego pairs), `40` epochs, best checkpoint selected by validation ROC-AUC.
- **Preprocessing**: Grayscale luminance channel (`256x256`), pixel values scaled to `[0, 1]`.
- **Evaluation Result**: `0.9660` ROC-AUC on custom gradient-adaptive LSB embedding over BOSSbase 1.01 cover pairs ($N=800$).
