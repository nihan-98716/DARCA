"""
Retrain ConvNeXtMaskNet on strictly deduplicated CASIA v2.0 (excluding all
SHA-256 and pHash overlaps with CASIA v1.0), export to FP32 ONNX, and evaluate
on all 1,721 unseen CASIA v1.0 images.
"""
import hashlib
import io
import json
import os
import random
import sys
import imagehash
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader
import torchvision.models as models
from PIL import Image, ImageChops
from sklearn.metrics import roc_auc_score, average_precision_score

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CASIA_ROOT = r"C:\Users\ASUS\.cache\kagglehub\datasets\sophatvathana\casia-dataset\versions\1"


def set_seed(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def make_6ch(raw_bytes: bytes) -> np.ndarray:
    img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    if img.size != (256, 256):
        img = img.resize((256, 256), Image.Resampling.BILINEAR)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    buf.seek(0)
    resaved = Image.open(buf).convert("RGB")
    ela = np.asarray(ImageChops.difference(img, resaved), dtype=np.float32)
    ela_norm = np.clip((ela - float(np.mean(ela))) / (float(np.std(ela)) + 1e-4), -3.0, 3.0) / 3.0
    rgb = np.asarray(img, dtype=np.float32) / 255.0
    return np.concatenate([rgb, ela_norm], axis=2).transpose(2, 0, 1).astype(np.float32)


class _BayarConv2d(nn.Module):
    def __init__(self, in_ch=3, out_ch=3):
        super().__init__()
        self.kernel = nn.Parameter(torch.randn(out_ch, in_ch, 5, 5) * 0.05)

    def forward(self, x):
        w = self.kernel.clone()
        mask = torch.ones_like(w)
        mask[:, :, 2, 2] = 0.0
        w_no_c = w * mask
        w_sum = w_no_c.sum(dim=(2, 3), keepdim=True) + 1e-6
        w_norm = w_no_c / w_sum * (-1.0)
        w_norm[:, :, 2, 2] = 1.0
        return F.conv2d(x, w_norm, padding=2)


class _ConvNeXtMaskNet(nn.Module):
    def __init__(self, pretrained=True):
        super().__init__()
        k1 = np.array([[0, 0, 0], [0, -1, 1], [0, 0, 0]], dtype=np.float32)
        k2 = np.array([[0, -1, 0], [-1, 4, -1], [0, -1, 0]], dtype=np.float32) / 4.0
        k3 = np.array([[-1, 2, -1], [2, -4, 2], [-1, 2, -1]], dtype=np.float32) / 4.0
        kernels = np.stack([k1, k2, k3], axis=0)
        w = np.zeros((9, 1, 3, 3), dtype=np.float32)
        for c in range(3):
            for k in range(3):
                w[c * 3 + k, 0] = kernels[k]
        self.register_buffer("srm_w", torch.from_numpy(w))
        self.register_buffer("mean", torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1))
        self.bayar = _BayarConv2d(3, 3)
        cnx = models.convnext_tiny(weights=models.ConvNeXt_Tiny_Weights.DEFAULT if pretrained else None)
        self.s1 = nn.Sequential(cnx.features[0], cnx.features[1])
        self.s2 = nn.Sequential(cnx.features[2], cnx.features[3])
        self.s3 = nn.Sequential(cnx.features[4], cnx.features[5])
        self.noise_net = nn.Sequential(
            nn.Conv2d(15, 32, 3, stride=2, padding=1, bias=False), nn.BatchNorm2d(32), nn.ReLU(inplace=True),
            nn.Conv2d(32, 64, 3, stride=2, padding=1, bias=False), nn.BatchNorm2d(64), nn.ReLU(inplace=True),
            nn.Conv2d(64, 64, 3, padding=1, bias=False), nn.BatchNorm2d(64), nn.ReLU(inplace=True),
        )
        self.up3 = nn.Conv2d(384, 96, 1)
        self.up2 = nn.Conv2d(192, 96, 1)
        self.fuse = nn.Sequential(
            nn.Conv2d(96 + 64, 96, 3, padding=1, bias=False), nn.BatchNorm2d(96), nn.ReLU(inplace=True),
            nn.Conv2d(96, 48, 3, padding=1, bias=False), nn.BatchNorm2d(48), nn.ReLU(inplace=True),
            nn.Conv2d(48, 1, 1),
        )

    def forward(self, x6):
        rgb = x6[:, :3]
        ela = x6[:, 3:]
        srm = F.conv2d(rgb, self.srm_w, padding=1, groups=3)
        srm = torch.clamp(srm / (srm.std(dim=(2, 3), keepdim=True) + 1e-4), -3.0, 3.0) / 3.0
        bay = self.bayar(rgb)
        bay = torch.clamp(bay / (bay.std(dim=(2, 3), keepdim=True) + 1e-4), -3.0, 3.0) / 3.0
        n_feat = self.noise_net(torch.cat([bay, srm, ela], dim=1))
        x_n = (rgb - self.mean) / self.std
        f1 = self.s1(x_n)
        f2 = self.s2(f1)
        f3 = self.s3(f2)
        p3 = F.interpolate(self.up3(f3), size=(64, 64), mode="bilinear", align_corners=False)
        p2 = F.interpolate(self.up2(f2), size=(64, 64), mode="bilinear", align_corners=False)
        sem = p3 + p2 + f1
        mask_logits = self.fuse(torch.cat([sem, n_feat], dim=1)).squeeze(1)
        return mask_logits


class ImgDataset(Dataset):
    def __init__(self, items, augment=False):
        self.items = items
        self.augment = augment

    def __len__(self):
        return len(self.items)

    def __getitem__(self, idx):
        path, lbl = self.items[idx]
        raw = open(path, "rb").read()
        arr = make_6ch(raw)
        if self.augment:
            if random.random() < 0.5:
                arr = np.flip(arr, axis=2).copy()
            if random.random() < 0.5:
                arr = np.flip(arr, axis=1).copy()
        return torch.from_numpy(arr), torch.tensor(lbl, dtype=torch.float32)


def main():
    set_seed(42)
    v1_dir = [os.path.join(CASIA_ROOT, d) for d in os.listdir(CASIA_ROOT) if "1" in d][0]
    v2_dir = [os.path.join(CASIA_ROOT, d) for d in os.listdir(CASIA_ROOT) if "2" in d][0]

    # 1. Index CASIA v1.0 (test set)
    v1_items, v1_shas, v1_phs = [], set(), set()
    for dp, _, fns in os.walk(v1_dir):
        b = os.path.basename(dp).lower()
        lbl = 0 if "au" in b else (1 if ("sp" in b or "tp" in b) else None)
        if lbl is None:
            continue
        for fn in fns:
            if fn.lower().endswith((".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp")):
                p = os.path.join(dp, fn)
                raw = open(p, "rb").read()
                v1_shas.add(hashlib.sha256(raw).hexdigest())
                v1_phs.add(str(imagehash.phash(Image.open(io.BytesIO(raw)).convert("RGB"))))
                v1_items.append((p, lbl))

    # 2. Index CASIA v2.0 excluding any SHA-256 or pHash overlap with CASIA v1.0
    v2_items = []
    excluded = 0
    for dp, _, fns in os.walk(v2_dir):
        b = os.path.basename(dp).lower()
        lbl = 0 if "au" in b else (1 if ("sp" in b or "tp" in b) else None)
        if lbl is None:
            continue
        for fn in fns:
            if fn.lower().endswith((".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp")):
                p = os.path.join(dp, fn)
                raw = open(p, "rb").read()
                sha = hashlib.sha256(raw).hexdigest()
                ph = str(imagehash.phash(Image.open(io.BytesIO(raw)).convert("RGB")))
                if sha in v1_shas or ph in v1_phs:
                    excluded += 1
                    continue
                v2_items.append((p, lbl))

    random.shuffle(v2_items)
    n_val = max(200, int(0.1 * len(v2_items)))
    val_items = v2_items[:n_val]
    tr_items = v2_items[n_val:]
    print(f"Train={len(tr_items)}, Val={len(val_items)}, Excluded_Overlap={excluded}, Test_CASIA1={len(v1_items)}")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    net = _ConvNeXtMaskNet(pretrained=True).to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=3e-4, weight_decay=1e-2)
    epochs = 6
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    bce = nn.BCEWithLogitsLoss()
    scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))

    tr_loader = DataLoader(ImgDataset(tr_items, augment=True), batch_size=32, shuffle=True, num_workers=0)
    val_loader = DataLoader(ImgDataset(val_items, augment=False), batch_size=32, shuffle=False, num_workers=0)

    best_auc = 0.0
    best_path = os.path.join(ROOT_DIR, "security", "gpu_forensic_convnext_model.pt")
    for ep in range(epochs):
        net.train()
        for xb, yb in tr_loader:
            xb, yb = xb.to(device), yb.to(device)
            opt.zero_grad()
            with torch.amp.autocast("cuda", enabled=(device.type == "cuda")):
                m = net(xb)
                vals, _ = torch.topk(m.view(m.size(0), -1), k=300, dim=1)
                loss = bce(vals.mean(dim=1), yb)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
        sched.step()

        net.eval()
        vy, vp = [], []
        with torch.no_grad():
            for xb, yb in val_loader:
                m = net(xb.to(device))
                vals, _ = torch.topk(m.view(m.size(0), -1), k=300, dim=1)
                vp.extend(torch.sigmoid(vals.mean(dim=1)).cpu().numpy().tolist())
                vy.extend(yb.numpy().tolist())
        vauc = float(roc_auc_score(vy, vp))
        print(f"Epoch {ep+1}/{epochs} val_auc={vauc:.4f}")
        if vauc >= best_auc:
            best_auc = vauc
            torch.save(net.state_dict(), best_path)

    # Export best to ONNX & evaluate on all unseen CASIA v1.0
    net.load_state_dict(torch.load(best_path, map_location="cpu", weights_only=True))
    net.cpu().eval()
    onnx_path = os.path.join(ROOT_DIR, "security", "convnext_masknet.onnx")
    torch.onnx.export(
        net, torch.randn(1, 6, 256, 256), onnx_path,
        input_names=["x6"], output_names=["mask_logits"],
        dynamic_axes={"x6": {0: "batch"}, "mask_logits": {0: "batch"}},
        opset_version=17,
    )

    test_loader = DataLoader(ImgDataset(v1_items, augment=False), batch_size=32, shuffle=False, num_workers=0)
    ty, tp = [], []
    net.to(device)
    with torch.no_grad():
        for xb, yb in test_loader:
            xb = xb.to(device)
            m1 = net(xb)
            m2 = net(torch.flip(xb, dims=[3]))
            m3 = net(torch.flip(xb, dims=[2]))
            m4 = net(torch.flip(xb, dims=[2, 3]))
            m_avg = 0.25 * (m1 + torch.flip(m2, dims=[2]) + torch.flip(m3, dims=[1]) + torch.flip(m4, dims=[1, 2]))
            vals, _ = torch.topk(m_avg.view(m_avg.size(0), -1), k=300, dim=1)
            tp.extend(torch.sigmoid(vals.mean(dim=1)).cpu().numpy().tolist())
            ty.extend(yb.numpy().tolist())

    ty, tp = np.array(ty), np.array(tp)
    roc = float(roc_auc_score(ty, tp))
    pr = float(average_precision_score(ty, tp))
    pred = (tp >= 0.75).astype(int)
    tp_c = int(np.sum((pred == 1) & (ty == 1)))
    fp_c = int(np.sum((pred == 1) & (ty == 0)))
    fn_c = int(np.sum((pred == 0) & (ty == 1)))
    tn_c = int(np.sum((pred == 0) & (ty == 0)))
    out = {
        "train_casia2_dedup_n": len(tr_items),
        "val_casia2_dedup_n": len(val_items),
        "excluded_overlap_from_train": excluded,
        "test_casia1_unseen_n": len(v1_items),
        "roc_auc": round(roc, 4),
        "pr_auc": round(pr, 4),
        "tau_0_75": {
            "precision": round(tp_c / (tp_c + fp_c) if (tp_c + fp_c) else 0.0, 4),
            "recall": round(tp_c / (tp_c + fn_c) if (tp_c + fn_c) else 0.0, 4),
            "fpr": round(fp_c / (fp_c + tn_c) if (fp_c + tn_c) else 0.0, 4),
        },
    }
    json.dump(out, open(os.path.join(ROOT_DIR, "testcont", "benchmark", "casia_dedup_retrained_eval.json"), "w"), indent=2)
    print("DEDUP_RETRAIN_DONE:", out)


if __name__ == "__main__":
    main()
