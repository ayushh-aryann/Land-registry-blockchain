"""Computer-vision validation for site-map images.

* OpenCV: noise (Laplacian variance), edge density, blank detection,
  resolution, histogram-based copy-paste detection.
* ResNet18 (torchvision) fine-tuned on synthetic authentic vs tampered
  pairs. Trains on first call if no saved checkpoint.
"""
from __future__ import annotations

import base64
import io
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import numpy as np

try:
    import cv2
    HAS_CV2 = True
except Exception:                              # pragma: no cover
    HAS_CV2 = False

try:
    import torch
    import torch.nn as nn
    from torchvision import models, transforms
    from PIL import Image, ImageDraw, ImageFont
    HAS_TORCH = True
except Exception:                              # pragma: no cover
    HAS_TORCH = False

log = logging.getLogger("vision_analyzer")

MODEL_DIR = Path(os.environ.get("MODEL_DIR", "backend/models/saved"))
MODEL_DIR.mkdir(parents=True, exist_ok=True)
CKPT = MODEL_DIR / "resnet18_tampering.pt"


@dataclass
class VisionResult:
    is_valid: bool
    tampering_score: float
    quality_score: float
    flags: List[str] = field(default_factory=list)
    width: int = 0
    height: int = 0
    laplacian_variance: float = 0.0
    edge_density: float = 0.0


# ---------------------------------------------------------------------------
# Synthetic image generation for ResNet training
# ---------------------------------------------------------------------------
def _make_authentic(seed: int) -> "Image.Image":
    rng = np.random.default_rng(seed)
    img = Image.new("RGB", (256, 256), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, 236, 236], outline="black", width=4)
    d.text((40, 40), f"PLOT-{seed:04d}", fill="black")
    d.text((40, 60), "100m x 80m", fill="black")
    d.line([(60, 200), (60, 220)], fill="black", width=2)  # north arrow
    d.text((50, 222), "N", fill="black")
    d.line([(150, 220), (200, 220)], fill="black", width=2)  # scale bar
    d.text((150, 222), "10m", fill="black")
    return img


def _make_tampered(seed: int) -> "Image.Image":
    img = _make_authentic(seed)
    arr = np.array(img)
    rng = np.random.default_rng(seed + 9999)
    noise = rng.integers(0, 80, arr.shape, dtype=np.uint8)
    arr = np.clip(arr.astype(int) + noise - 40, 0, 255).astype(np.uint8)
    # paste a region
    x, y, w, h = rng.integers(40, 150), rng.integers(40, 150), 60, 40
    arr[y:y + h, x:x + w] = rng.integers(0, 255, (h, w, 3), dtype=np.uint8)
    return Image.fromarray(arr)


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------
def _build_model() -> "nn.Module":
    m = models.resnet18(weights=None)
    m.fc = nn.Linear(m.fc.in_features, 2)
    return m


_MODEL: Optional["nn.Module"] = None
_TFM = None


def _ensure_model() -> Optional["nn.Module"]:
    global _MODEL, _TFM
    if not HAS_TORCH:
        return None
    if _MODEL is not None:
        return _MODEL
    _TFM = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])
    m = _build_model()
    if CKPT.exists():
        log.info("Loading vision checkpoint from %s", CKPT)
        m.load_state_dict(torch.load(CKPT, map_location="cpu"))
        m.eval()
        _MODEL = m
        return m

    log.info("Training vision model on 200 synthetic image pairs")
    n = 200
    xs, ys = [], []
    for i in range(n):
        xs.append(_TFM(_make_authentic(i)))
        ys.append(0)
        xs.append(_TFM(_make_tampered(i)))
        ys.append(1)
    X = torch.stack(xs)
    Y = torch.tensor(ys)

    opt = torch.optim.Adam(m.parameters(), lr=1e-3)
    crit = nn.CrossEntropyLoss()
    m.train()
    for epoch in range(3):
        # mini-batches of 16
        idx = torch.randperm(len(X))
        total = 0.0
        for i in range(0, len(X), 16):
            sl = idx[i:i + 16]
            opt.zero_grad()
            out = m(X[sl])
            loss = crit(out, Y[sl])
            loss.backward()
            opt.step()
            total += float(loss)
        log.info("epoch %d loss=%.4f", epoch, total)
    m.eval()
    torch.save(m.state_dict(), CKPT)
    _MODEL = m
    return m


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def _decode(image_bytes_or_b64) -> Optional[np.ndarray]:
    if image_bytes_or_b64 is None:
        return None
    if isinstance(image_bytes_or_b64, str):
        try:
            data = base64.b64decode(image_bytes_or_b64.split(",")[-1])
        except Exception:
            return None
    else:
        data = image_bytes_or_b64
    if not HAS_CV2:
        return None
    arr = np.frombuffer(data, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def analyze(image_bytes_or_b64) -> VisionResult:
    flags: List[str] = []
    img = _decode(image_bytes_or_b64)
    if img is None:
        return VisionResult(is_valid=False, tampering_score=1.0, quality_score=0.0,
                            flags=["could_not_decode"], width=0, height=0)
    h, w = img.shape[:2]

    # Resolution
    if w < 200 or h < 200:
        flags.append("low_resolution")

    # Blank detection
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if float(gray.std()) < 5.0:
        flags.append("blank_image")

    # Laplacian variance (focus / noise)
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if lap_var < 30.0:
        flags.append("excessive_blur")
    if lap_var > 5000.0:
        flags.append("excessive_noise")

    # Edge density
    edges = cv2.Canny(gray, 50, 150)
    edge_density = float(edges.sum() / (255 * edges.size))
    if edge_density > 0.35:
        flags.append("high_edge_density")
    if edge_density < 0.005:
        flags.append("no_structural_features")

    # Histogram copy-paste hint: split the image into 4 quadrants and
    # compute pairwise histogram correlations - strong duplicates are
    # suspicious.
    halves = [
        gray[:h // 2, :w // 2], gray[:h // 2, w // 2:],
        gray[h // 2:, :w // 2], gray[h // 2:, w // 2:],
    ]
    hists = [cv2.calcHist([q], [0], None, [32], [0, 256]) for q in halves]
    for h_ in hists:
        cv2.normalize(h_, h_)
    max_corr = 0.0
    for i in range(4):
        for j in range(i + 1, 4):
            c = float(cv2.compareHist(hists[i], hists[j], cv2.HISTCMP_CORREL))
            if c > max_corr:
                max_corr = c
    if max_corr > 0.99:
        flags.append("possible_copy_paste")

    # CNN tampering score
    tampering_score = 0.5
    if HAS_TORCH:
        try:
            m = _ensure_model()
            if m is not None:
                pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
                x = _TFM(pil).unsqueeze(0)
                with torch.no_grad():
                    p = torch.softmax(m(x), dim=1)[0]
                tampering_score = float(p[1])
                if tampering_score > 0.6:
                    flags.append("cnn_flagged_tampered")
        except Exception as e:                  # pragma: no cover
            log.warning("CNN inference failed: %s", e)

    quality_score = 1.0 - min(1.0, len(flags) * 0.2)
    is_valid = tampering_score < 0.6 and "low_resolution" not in flags and "blank_image" not in flags

    return VisionResult(
        is_valid=is_valid,
        tampering_score=tampering_score,
        quality_score=quality_score,
        flags=flags,
        width=w, height=h,
        laplacian_variance=lap_var,
        edge_density=edge_density,
    )
