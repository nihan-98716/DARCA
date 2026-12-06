"""
DARC-X 300-Image Forensic Calibration Benchmark
Generates Set A (100 Authentic JPEGs at Q75/85/95),
Set B (100 Spliced JPEGs), and Set C (100 Steganographic JPEGs at 0.05/0.10/0.20 payload),
extracts 5D forensic features, and trains + cross-validates `statistical_calibrator.py`.
"""
import io
import os
import sys
import json
import numpy as np
from PIL import Image

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SECURITY_DIR = os.path.join(ROOT_DIR, "security")
if SECURITY_DIR not in sys.path:
    sys.path.insert(0, SECURITY_DIR)

from statistical_calibrator import extract_forensic_features, train_and_calibrate


def _make_natural_base(rng: np.random.Generator, size: int = 128) -> np.ndarray:
    """Generates smooth natural-like gradient + low-frequency Perlin-style texture."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    base = (
        128.0
        + 40.0 * np.sin(x / rng.uniform(12.0, 28.0) + rng.uniform(0, 3.14))
        + 35.0 * np.cos(y / rng.uniform(12.0, 28.0) + rng.uniform(0, 3.14))
    )
    # Add natural camera sensor noise
    noise = rng.normal(0.0, rng.uniform(2.0, 5.0), size=(size, size))
    img = np.clip(base + noise, 0, 255).astype(np.uint8)
    return np.stack([img, np.clip(img * 0.96, 0, 255).astype(np.uint8), np.clip(img * 0.92, 0, 255).astype(np.uint8)], axis=-1)


def _to_jpeg_bytes(arr: np.ndarray, quality: int) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def run_300_image_benchmark():
    rng = np.random.default_rng(2026)
    features = []
    labels = []
    qualities = [75, 85, 95]
    payloads = [0.05, 0.10, 0.20]

    # Set A: 100 Authentic camera-like JPEGs
    for i in range(100):
        arr = _make_natural_base(rng)
        jb = _to_jpeg_bytes(arr, qualities[i % 3])
        features.append(extract_forensic_features(jb))
        labels.append(0)

    # Set B: 100 Spliced images (high-frequency foreign patch + double-compression mismatch)
    for i in range(100):
        arr = _make_natural_base(rng)
        # Recompress base at Q85, then splice a Q95 high-texture patch
        base_jb = _to_jpeg_bytes(arr, 85)
        base_arr = np.array(Image.open(io.BytesIO(base_jb)).convert("RGB"))
        px, py = int(rng.integers(16, 64)), int(rng.integers(16, 64))
        pw, ph = 32, 32
        patch = rng.integers(30, 230, size=(ph, pw, 3), dtype=np.uint8)
        base_arr[py:py + ph, px:px + pw] = patch
        jb = _to_jpeg_bytes(base_arr, 95)
        features.append(extract_forensic_features(jb))
        labels.append(1)

    # Set C: 100 Steganographic images (periodic/LSB perturbation at 0.05, 0.10, 0.20 rates)
    for i in range(100):
        arr = _make_natural_base(rng)
        rate = payloads[i % 3]
        stego = arr.copy().astype(np.int16)
        mask = rng.random(stego.shape[:2]) < rate
        # Periodic lattice + bit perturbation mimicking JSteg/F5 AC modification
        yy, xx = np.mgrid[0:128, 0:128]
        lattice = (((xx % 4 == 0) & (yy % 4 == 0)) | mask).astype(np.int16)
        delta = rng.choice([-12, 12], size=stego.shape[:2]) * lattice
        for c in range(3):
            stego[:, :, c] = np.clip(stego[:, :, c] + delta, 0, 255)
        jb = _to_jpeg_bytes(stego.astype(np.uint8), 90)
        features.append(extract_forensic_features(jb))
        labels.append(1)

    model = train_and_calibrate(np.array(features), np.array(labels), k_folds=5)
    out_summary = os.path.join(os.path.dirname(__file__), "benchmark_results.json")
    with open(out_summary, "w", encoding="utf-8") as f:
        json.dump(model["benchmark_metrics"], f, indent=2)
    print("[BENCHMARK COMPLETE] 300-image 5-fold CV metrics:")
    print(json.dumps(model["benchmark_metrics"], indent=2))


if __name__ == "__main__":
    run_300_image_benchmark()
