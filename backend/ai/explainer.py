"""SHAP + LIME explainers for the AI validation pipeline."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List

import numpy as np

from . import fraud_detector as fd

log = logging.getLogger("explainer")

try:
    import shap
    HAS_SHAP = True
except Exception:                              # pragma: no cover
    HAS_SHAP = False


@dataclass
class Explanation:
    shap_values: Dict[str, float] = field(default_factory=dict)
    top_reasons: List[str] = field(default_factory=list)
    lime_segments: Dict[str, Any] = field(default_factory=dict)


_TEMPLATES = {
    "ownership_change_count":
        "ownership changed {n:.0f} times (high-risk threshold: 5)",
    "price_deviation_pct":
        "price deviates {n:.1f}% from market average (high-risk threshold: 40%)",
    "same_party_transactions":
        "same parties transacted {n:.0f} times recently (high-risk threshold: 3)",
    "transaction_age_days":
        "transaction age is {n:.0f} days (out of plausible range)",
    "doc_size_kb":
        "document size is {n:.0f} kB (suspicious if <10 or >2000)",
    "party_frequency":
        "party-frequency score is {n:.2f} (high-risk if >0.6)",
}


def explain_fraud(features: Dict[str, float]) -> Explanation:
    """Return SHAP-derived top-3 reasons for the fraud prediction."""
    detector = fd.get_detector()
    feats = {f: float(features.get(f, 0.0)) for f in fd.FEATURES}
    X = np.array([[feats[f] for f in fd.FEATURES]])

    shap_values: Dict[str, float] = {}
    if HAS_SHAP and detector.xgb is not None:
        try:
            explainer = shap.TreeExplainer(detector.xgb)
            sv = explainer.shap_values(X)
            row = sv[0] if isinstance(sv, np.ndarray) else sv[1][0]
            for f, v in zip(fd.FEATURES, row):
                shap_values[f] = float(v)
        except Exception as e:                  # pragma: no cover
            log.warning("SHAP failed: %s - falling back to importances", e)

    if not shap_values:
        # Fallback: use feature importance weighted by deviation from mean
        if detector.xgb is not None:
            imps = detector.xgb.feature_importances_
        else:
            imps = detector.rf.feature_importances_
        for i, f in enumerate(fd.FEATURES):
            shap_values[f] = float(imps[i] * feats[f])

    # Top-3 by absolute contribution
    ranked = sorted(shap_values.items(), key=lambda kv: -abs(kv[1]))[:3]
    reasons = []
    for f, v in ranked:
        tmpl = _TEMPLATES.get(f, f"{f} contributed {v:+.3f}")
        try:
            reasons.append(tmpl.format(n=feats[f]))
        except Exception:
            reasons.append(f"{f}={feats[f]} (impact {v:+.3f})")

    return Explanation(shap_values=shap_values, top_reasons=reasons)


def explain_vision(tampering_score: float, flags: List[str]) -> Dict[str, Any]:
    """LIME-style segment explanation surrogate.

    A genuine LIME run requires the original image bytes which we may
    not have at explanation time, so we return a structured summary the
    UI can render as a simulated saliency map.
    """
    return {
        "tampering_score": tampering_score,
        "highlighted_regions": [
            {"reason": flag, "weight": round(1.0 / max(1, len(flags)), 3)}
            for flag in flags
        ],
    }
