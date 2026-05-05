"""Concurrent multi-modal validator: fraud + NLP + vision.

Decision rule:  combined_risk = w_f * fraud + w_n * nlp + w_v * vision
                approved = combined_risk < tau

Default weights and threshold come from environment variables so they
can be tuned without code changes:

    TAU=0.35
    W_FRAUD=0.5  W_NLP=0.3  W_VISION=0.2
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

from . import explainer as expl
from . import fraud_detector as fd
from . import nlp_analyzer as nl
from . import vision_analyzer as vis

log = logging.getLogger("combined_validator")

TAU      = float(os.environ.get("TAU", "0.35"))
W_FRAUD  = float(os.environ.get("W_FRAUD", "0.5"))
W_NLP    = float(os.environ.get("W_NLP",   "0.3"))
W_VISION = float(os.environ.get("W_VISION","0.2"))


@dataclass
class CombinedReport:
    approved: bool
    combined_risk: float
    threshold: float
    fraud:  Dict[str, Any] = field(default_factory=dict)
    nlp:    Dict[str, Any] = field(default_factory=dict)
    vision: Dict[str, Any] = field(default_factory=dict)
    explanation: Dict[str, Any] = field(default_factory=dict)
    timing_ms: Dict[str, float] = field(default_factory=dict)
    decision_reason: str = ""


# ---------------------------------------------------------------------------
# Async wrappers (all underlying calls are CPU-bound, run in thread pool)
# ---------------------------------------------------------------------------
async def _run_fraud(features: Dict[str, float]) -> fd.FraudPrediction:
    return await asyncio.to_thread(fd.predict, features)


async def _run_nlp(deed_text: str, parcel_id: Optional[str],
                   seller: Optional[str], buyer: Optional[str]) -> nl.NLPResult:
    return await asyncio.to_thread(nl.analyze, deed_text, parcel_id, seller, buyer)


async def _run_vision(image_bytes_or_b64) -> vis.VisionResult:
    return await asyncio.to_thread(vis.analyze, image_bytes_or_b64)


# ---------------------------------------------------------------------------
# Public coroutine
# ---------------------------------------------------------------------------
async def validate(payload: Dict[str, Any]) -> CombinedReport:
    """`payload` keys:
        features          - tabular dict for fraud detector
        deed_text         - str
        parcel_id         - str
        seller_name       - str
        buyer_name        - str
        site_map_image    - bytes | base64 str | None
    """
    t0 = time.perf_counter()

    fraud_task = _run_fraud(payload.get("features", {}))
    nlp_task = _run_nlp(
        payload.get("deed_text", "") or "",
        payload.get("parcel_id"),
        payload.get("seller_name"),
        payload.get("buyer_name"),
    )
    vision_task = _run_vision(payload.get("site_map_image"))

    fraud_pred, nlp_res, vision_res = await asyncio.gather(
        fraud_task, nlp_task, vision_task
    )

    t1 = time.perf_counter()

    risk = (
        W_FRAUD  * fraud_pred.risk_score +
        W_NLP    * nlp_res.risk_score +
        W_VISION * vision_res.tampering_score
    )
    approved = risk < TAU

    explanation = asdict(expl.explain_fraud(payload.get("features", {})))
    explanation["vision"] = expl.explain_vision(vision_res.tampering_score, vision_res.flags)

    reason = "approved: combined risk under threshold"
    if not approved:
        if fraud_pred.is_fraud:
            reason = "rejected: fraud detector flagged anomalous transaction features"
        elif not nlp_res.is_valid:
            reason = "rejected: NLP found inconsistencies in the deed text"
        elif not vision_res.is_valid:
            reason = "rejected: site map appears tampered or low-quality"
        else:
            reason = "rejected: aggregate weighted risk exceeded threshold"

    return CombinedReport(
        approved=approved,
        combined_risk=float(risk),
        threshold=TAU,
        fraud={
            "risk_score": fraud_pred.risk_score,
            "is_fraud":   fraud_pred.is_fraud,
            "confidence": fraud_pred.confidence,
            "feature_importances": fraud_pred.feature_importances,
        },
        nlp={
            "is_valid":   nlp_res.is_valid,
            "risk_score": nlp_res.risk_score,
            "flags":      nlp_res.flags,
            "entities":   nlp_res.entities,
            "confidence": nlp_res.confidence,
        },
        vision={
            "is_valid":         vision_res.is_valid,
            "tampering_score":  vision_res.tampering_score,
            "quality_score":    vision_res.quality_score,
            "flags":            vision_res.flags,
            "width":            vision_res.width,
            "height":           vision_res.height,
            "laplacian_var":    vision_res.laplacian_variance,
        },
        explanation=explanation,
        timing_ms={
            "validation_total_ms": (t1 - t0) * 1000.0,
        },
        decision_reason=reason,
    )
