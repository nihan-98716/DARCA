from PIL import Image, ImageChops, ImageEnhance
import json
import os
import numpy as np
import io

STEGO_MODEL_PATH = os.path.join(os.path.dirname(__file__), "stego_model.json")
GPU_STEGO_MODEL_PATH = os.path.join(os.path.dirname(__file__), "gpu_stego_model.pt")
_GPU_STEGO_CACHE = None


def _cooc_1d(d1: np.ndarray, d2: np.ndarray, T: int = 3) -> np.ndarray:
    c1 = np.clip(d1, -T, T) + T
    c2 = np.clip(d2, -T, T) + T
    bins = 2 * T + 1
    idx = c1.ravel() * bins + c2.ravel()
    h = np.bincount(idx, minlength=bins * bins).astype(np.float64)
    return h / (h.sum() + 1e-12)


def extract_stego_features(arr_rgb_or_l: np.ndarray) -> np.ndarray:
    """
    Extracts 504-dim SPAM + SRM + RS-analysis + PoV steganalysis features
    from a grayscale or RGB uint8 image array.
    """
    if arr_rgb_or_l.ndim == 3:
        arr_l = np.rint(0.299 * arr_rgb_or_l[:, :, 0] + 0.587 * arr_rgb_or_l[:, :, 1] + 0.114 * arr_rgb_or_l[:, :, 2]).astype(np.int16)
    else:
        arr_l = arr_rgb_or_l.astype(np.int16)

    H, W = arr_l.shape
    lsb = arr_l & 1
    ones_ratio = float(np.mean(lsb))
    horiz_same = float(np.mean(lsb[:, :-1] == lsb[:, 1:]))
    vert_same = float(np.mean(lsb[:-1, :] == lsb[1:, :]))
    diag_same = float(np.mean(lsb[:-1, :-1] == lsb[1:, 1:]))

    hist = np.bincount(np.clip(arr_l, 0, 255).ravel(), minlength=256).astype(np.float64)
    even = hist[0:256:2]
    odd = hist[1:256:2]
    denom = even + odd
    valid = denom > 10
    pov_imbalance = float(np.mean(np.abs(even[valid] - odd[valid]) / denom[valid])) if np.any(valid) else 0.0
    exp = denom[valid] / 2.0
    chi2_pov = float(np.mean(((even[valid] - exp) ** 2) / (exp + 1e-6))) if np.any(valid) else 0.0

    # RS Steganalysis on 2x2 blocks
    h2, w2 = (H // 2) * 2, (W // 2) * 2
    blocks = arr_l[:h2, :w2].reshape(h2 // 2, 2, w2 // 2, 2).transpose(0, 2, 1, 3).reshape(-1, 4)
    s_orig = np.abs(blocks[:, 0] - blocks[:, 1]) + np.abs(blocks[:, 1] - blocks[:, 3]) + np.abs(blocks[:, 3] - blocks[:, 2]) + np.abs(blocks[:, 2] - blocks[:, 0])
    b_p = blocks.copy()
    b_p[:, 1] ^= 1
    b_p[:, 2] ^= 1
    s_p = np.abs(b_p[:, 0] - b_p[:, 1]) + np.abs(b_p[:, 1] - b_p[:, 3]) + np.abs(b_p[:, 3] - b_p[:, 2]) + np.abs(b_p[:, 2] - b_p[:, 0])
    b_m = blocks.copy()
    b_m[:, 1] = np.clip(((b_m[:, 1] + 1) ^ 1) - 1, 0, 255)
    b_m[:, 2] = np.clip(((b_m[:, 2] + 1) ^ 1) - 1, 0, 255)
    s_m = np.abs(b_m[:, 0] - b_m[:, 1]) + np.abs(b_m[:, 1] - b_m[:, 3]) + np.abs(b_m[:, 3] - b_m[:, 2]) + np.abs(b_m[:, 2] - b_m[:, 0])

    rm = float(np.mean(s_p > s_orig))
    sm = float(np.mean(s_p < s_orig))
    r_m = float(np.mean(s_m > s_orig))
    s_m_val = float(np.mean(s_m < s_orig))

    bit1 = (arr_l >> 1) & 1
    lsb_bit1_corr = float(np.mean(lsb == bit1))
    lsb_bit1_d1 = float(np.mean((lsb[:, 1:] ^ lsb[:, :-1]) == (bit1[:, 1:] ^ bit1[:, :-1])))

    scalar_feats = np.array([
        ones_ratio, horiz_same, vert_same, diag_same,
        pov_imbalance, chi2_pov,
        rm, sm, r_m, s_m_val, rm - r_m, sm - s_m_val,
        lsb_bit1_corr, lsb_bit1_d1,
    ], dtype=np.float64)

    # SPAM + SRM 2nd-order co-occurrences (490-dim)
    feats = [scalar_feats]
    dh = arr_l[:, 1:] - arr_l[:, :-1]
    dv = arr_l[1:, :] - arr_l[:-1, :]
    feats.append(_cooc_1d(dh[:, :-1], dh[:, 1:], T=3))
    feats.append(_cooc_1d(dv[:-1, :], dv[1:, :], T=3))

    d2h = arr_l[:, 2:] - 2 * arr_l[:, 1:-1] + arr_l[:, :-2]
    d2v = arr_l[2:, :] - 2 * arr_l[1:-1, :] + arr_l[:-2, :]
    feats.append(_cooc_1d(d2h[:, :-1], d2h[:, 1:], T=3))
    feats.append(_cooc_1d(d2v[:-1, :], d2v[1:, :], T=3))

    d3h = arr_l[:, 3:] - 3 * arr_l[:, 2:-1] + 3 * arr_l[:, 1:-2] - arr_l[:, :-3]
    d3v = arr_l[3:, :] - 3 * arr_l[2:-1, :] + 3 * arr_l[1:-2, :] - arr_l[:-3, :]
    feats.append(_cooc_1d(d3h[:, :-1], d3h[:, 1:], T=3))
    feats.append(_cooc_1d(d3v[:-1, :], d3v[1:, :], T=3))

    lap = (
        -arr_l[:-2, :-2] + 2 * arr_l[:-2, 1:-1] - arr_l[:-2, 2:]
        + 2 * arr_l[1:-1, :-2] - 4 * arr_l[1:-1, 1:-1] + 2 * arr_l[1:-1, 2:]
        - arr_l[2:, :-2] + 2 * arr_l[2:, 1:-1] - arr_l[2:, 2:]
    )
    lap_q = np.rint(lap / 4.0).astype(np.int16)
    feats.append(_cooc_1d(lap_q[:, :-1], lap_q[:, 1:], T=3))
    feats.append(_cooc_1d(lap_q[:-1, :], lap_q[1:, :], T=3))

    f = arr_l.astype(np.float64)
    kv = (
        -f[:-4, :-4] + 2*f[:-4, 1:-3] - 2*f[:-4, 2:-2] + 2*f[:-4, 3:-1] - f[:-4, 4:]
        + 2*f[1:-3, :-4] - 6*f[1:-3, 1:-3] + 8*f[1:-3, 2:-2] - 6*f[1:-3, 3:-1] + 2*f[1:-3, 4:]
        - 2*f[2:-2, :-4] + 8*f[2:-2, 1:-3] - 12*f[2:-2, 2:-2] + 8*f[2:-2, 3:-1] - 2*f[2:-2, 4:]
        + 2*f[3:-1, :-4] - 6*f[3:-1, 1:-3] + 8*f[3:-1, 2:-2] - 6*f[3:-1, 3:-1] + 2*f[3:-1, 4:]
        - f[4:, :-4] + 2*f[4:, 1:-3] - 2*f[4:, 2:-2] + 2*f[4:, 3:-1] - f[4:, 4:]
    ) / 12.0
    kv_q = np.rint(kv * 2.0).astype(np.int16)
    feats.append(_cooc_1d(kv_q[:, :-1], kv_q[:, 1:], T=3))
    feats.append(_cooc_1d(kv_q[:-1, :], kv_q[1:, :], T=3))

    return np.concatenate(feats)


def _score_gpu_stego(arr_rgb_or_l: np.ndarray) -> float:
    global _GPU_STEGO_CACHE
    if not os.path.exists(GPU_STEGO_MODEL_PATH):
        return -1.0
    try:
        import torch
        import torch.nn as nn
        import torch.nn.functional as F
    except ImportError:
        return -1.0

    if _GPU_STEGO_CACHE is None:
        class _ResBlock(nn.Module):
            def __init__(self, ch):
                super().__init__()
                self.conv1 = nn.Conv2d(ch, ch, 3, padding=1, bias=False)
                self.bn1 = nn.BatchNorm2d(ch)
                self.conv2 = nn.Conv2d(ch, ch, 3, padding=1, bias=False)
                self.bn2 = nn.BatchNorm2d(ch)

            def forward(self, x):
                out = F.relu(self.bn1(self.conv1(x)), inplace=True)
                out = self.bn2(self.conv2(out))
                return F.relu(x + out, inplace=True)

        class _SRNetBoss(nn.Module):
            def __init__(self):
                super().__init__()
                kernels = []
                for dy, dx in [(0, 1), (1, 0), (1, 1), (1, -1)]:
                    k = np.zeros((5, 5), dtype=np.float32); k[2, 2] = -1.0; k[2 + dy, 2 + dx] = 1.0; kernels.append(k)
                for dy, dx in [(0, 1), (1, 0), (1, 1), (1, -1)]:
                    k = np.zeros((5, 5), dtype=np.float32); k[2 - dy, 2 - dx] = 1.0; k[2, 2] = -2.0; k[2 + dy, 2 + dx] = 1.0; kernels.append(k / 2.0)
                for dy, dx in [(0, 1), (1, 0), (1, 1), (1, -1)]:
                    k = np.zeros((5, 5), dtype=np.float32)
                    k[2 - dy, 2 - dx] = -1.0; k[2, 2] = 3.0; k[2 + dy, 2 + dx] = -3.0; k[2 + 2 * dy, 2 + 2 * dx] = 1.0
                    kernels.append(k / 3.0)
                for m in [
                    np.array([[-1, 2, -1], [2, -4, 2], [-1, 2, -1]], dtype=np.float32) / 4.0,
                    np.array([[0, -1, 0], [-1, 4, -1], [0, -1, 0]], dtype=np.float32) / 4.0,
                    np.array([[-1, 2, -1], [2, -4, 2], [0, 0, 0]], dtype=np.float32) / 4.0,
                    np.array([[-1, 2, 0], [2, -4, 0], [-1, 2, 0]], dtype=np.float32) / 4.0,
                ]:
                    k = np.zeros((5, 5), dtype=np.float32); k[1:4, 1:4] = m; kernels.append(k)
                kv = np.array([[-1, 2, -2, 2, -1], [2, -6, 8, -6, 2], [-2, 8, -12, 8, -2], [2, -6, 8, -6, 2], [-1, 2, -2, 2, -1]], dtype=np.float32) / 12.0
                e_top = np.array([[-1, 2, -2, 2, -1], [2, -6, 8, -6, 2], [-2, 8, -12, 8, -2], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]], dtype=np.float32) / 12.0
                kernels.extend([kv, e_top, e_top.T.copy(), np.flipud(e_top).copy()])
                self.register_buffer("srm_bank", torch.from_numpy(np.stack(kernels, axis=0)[:, None, :, :]))
                self.stem = nn.Sequential(nn.Conv2d(20, 32, 3, padding=1, bias=False), nn.BatchNorm2d(32), nn.Hardtanh(-3.0, 3.0))
                self.unpooled = nn.Sequential(_ResBlock(32), _ResBlock(32))
                self.down1 = nn.Sequential(nn.Conv2d(32, 64, 3, padding=1, bias=False), nn.BatchNorm2d(64), nn.ReLU(inplace=True), nn.AvgPool2d(2), _ResBlock(64))
                self.down2 = nn.Sequential(nn.Conv2d(64, 128, 3, padding=1, bias=False), nn.BatchNorm2d(128), nn.ReLU(inplace=True), nn.AvgPool2d(2), _ResBlock(128))
                self.down3 = nn.Sequential(nn.Conv2d(128, 256, 3, padding=1, bias=False), nn.BatchNorm2d(256), nn.ReLU(inplace=True), nn.AdaptiveAvgPool2d(1))
                self.head = nn.Sequential(nn.Flatten(), nn.Dropout(0.3), nn.Linear(256, 1))

            def forward(self, x):
                res = torch.clamp(F.conv2d(x, self.srm_bank, padding=2), -5.0, 5.0)
                h = self.unpooled(self.stem(res))
                return self.head(self.down3(self.down2(self.down1(h)))).squeeze(1)

        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        net = _SRNetBoss().to(device)
        net.load_state_dict(torch.load(GPU_STEGO_MODEL_PATH, map_location=device, weights_only=True))
        net.eval()
        _GPU_STEGO_CACHE = (net, device)

    net, device = _GPU_STEGO_CACHE
    if arr_rgb_or_l.ndim == 3:
        if np.array_equal(arr_rgb_or_l[:, :, 0], arr_rgb_or_l[:, :, 1]) and np.array_equal(arr_rgb_or_l[:, :, 0], arr_rgb_or_l[:, :, 2]):
            arr_l = arr_rgb_or_l[:, :, 0].astype(np.float32)
        else:
            arr_l = (0.299 * arr_rgb_or_l[:, :, 0] + 0.587 * arr_rgb_or_l[:, :, 1] + 0.114 * arr_rgb_or_l[:, :, 2]).astype(np.float32)
    else:
        arr_l = arr_rgb_or_l.astype(np.float32)
    # Preserve 1:1 pixel LSBs on ultra-high-res (>2 MP) images via center crop so 4 GB GPUs never OOM
    H, W = arr_l.shape
    if H * W > 2_097_152:
        ch, cw = min(H, 1024), min(W, 1024)
        y0, x0 = (H - ch) // 2, (W - cw) // 2
        arr_l = arr_l[y0:y0 + ch, x0:x0 + cw]
    with torch.no_grad():
        xb0 = torch.from_numpy(arr_l[None, None, :, :]).to(device)
        xb_f = torch.flip(xb0, dims=[3])
        views = [
            xb0,
            torch.rot90(xb0, 1, dims=[2, 3]),
            torch.rot90(xb0, 2, dims=[2, 3]),
            torch.rot90(xb0, 3, dims=[2, 3]),
            xb_f,
            torch.rot90(xb_f, 1, dims=[2, 3]),
            torch.rot90(xb_f, 2, dims=[2, 3]),
            torch.rot90(xb_f, 3, dims=[2, 3]),
        ]
        if xb0.shape[2] == xb0.shape[3] and (xb0.shape[2] * xb0.shape[3]) <= 1_048_576:
            return float(torch.sigmoid(net(torch.cat(views, dim=0))).mean().item())
        probs = [float(torch.sigmoid(net(v)).item()) for v in views]
        return float(sum(probs) / len(probs))


def _score_stego_model(feats: np.ndarray) -> float:
    if not os.path.exists(STEGO_MODEL_PATH):
        return -1.0
    try:
        with open(STEGO_MODEL_PATH, "r", encoding="utf-8") as f:
            m = json.load(f)
        mean = np.asarray(m["mean"], dtype=np.float64)
        std = np.asarray(m["std"], dtype=np.float64)
        std = np.where(std < 1e-6, 1.0, std)
        w = np.asarray(m["weights"], dtype=np.float64)
        b = float(m["bias"])
        z = float(np.dot((feats - mean) / std, w) + b)
        z = max(-30.0, min(30.0, z))
        return 1.0 / (1.0 + float(np.exp(-z)))
    except Exception:
        return -1.0


def compute_ela(image_bytes: bytes, quality=90) -> bytes:
    """Returns PNG bytes of an ELA heatmap. Higher brightness = region more
    likely to have been edited. This is a HEURISTIC signal, never the
    verification verdict — the verdict always comes from crypto_engine.verify_chain."""
    original = Image.open(io.BytesIO(image_bytes)).convert("RGB")

    buf = io.BytesIO()
    original.save(buf, "JPEG", quality=quality)
    buf.seek(0)
    resaved = Image.open(buf)

    diff = ImageChops.difference(original, resaved)
    extrema = diff.getextrema()
    max_diff = max([ex[1] for ex in extrema]) or 1
    scale = 255.0 / max_diff
    diff = ImageEnhance.Brightness(diff).enhance(scale)

    out = io.BytesIO()
    diff.save(out, "PNG")
    return out.getvalue()


def compute_lsb_steganography(image_bytes: bytes) -> dict:
    """
    Extracts the Least Significant Bit (LSB) plane across RGB channels,
    computes bit-plane entropy & PoV balance heuristics, and returns a PNG
    visualization of the LSB noise plane.
    """
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    arr = np.asarray(img, dtype=np.uint8)
    lsb = (arr & 1)

    # Bit-plane balance and Shannon entropy
    ones_ratio = float(np.mean(lsb))
    zeros_ratio = 1.0 - ones_ratio
    entropy = 0.0
    for p in (ones_ratio, zeros_ratio):
        if p > 0:
            entropy -= p * float(np.log2(p))

    # Spatial correlation between adjacent LSBs (random hidden payloads ~ 0.50)
    horiz_same = float(np.mean(lsb[:, :-1, :] == lsb[:, 1:, :]))
    balance_score = 1.0 - abs(ones_ratio - 0.5) * 2.0

    # Use GPU StegoSRMNet if available, else calibrated SPAM + RS + PoV model
    stego_prob = _score_gpu_stego(arr)
    if stego_prob < 0.0:
        stego_feats = extract_stego_features(arr)
        stego_prob = _score_stego_model(stego_feats)
    if stego_prob >= 0.0:
        stego_suspect = bool(stego_prob >= 0.5)
    else:
        stego_suspect = bool(entropy > 0.995 and abs(horiz_same - 0.5) < 0.03 and balance_score > 0.96)
        stego_prob = round(entropy if stego_suspect else (1.0 - balance_score) * 0.25, 4)

    # Amplify 0/1 -> 0/255 for visual inspection
    vis = (lsb * 255).astype(np.uint8)
    vis_img = Image.fromarray(vis, mode="RGB")
    out = io.BytesIO()
    vis_img.save(out, "PNG")

    summary = (
        f"LSB entropy={entropy:.4f} bits/bit, 1-bit ratio={ones_ratio:.3f}, "
        f"spatial-match={horiz_same:.3f}, P(Stego)={stego_prob:.3f} — "
        + ("Potential LSB/adaptive steganography detected" if stego_suspect else "Natural LSB distribution")
    )
    return {
        "lsb_png_bytes": out.getvalue(),
        "lsb_entropy": round(entropy, 4),
        "lsb_ones_ratio": round(ones_ratio, 4),
        "lsb_spatial_match": round(horiz_same, 4),
        "stego_probability": round(float(stego_prob), 4),
        "stego_suspect": stego_suspect,
        "summary": summary,
    }
