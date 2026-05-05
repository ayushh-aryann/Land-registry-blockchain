"""Direct AI validation endpoints (useful for the React pipeline animation)."""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.ai import combined_validator, explainer, fraud_detector, nlp_analyzer, vision_analyzer
from backend.utils.auth import get_current_user

router = APIRouter(prefix="/api/validate", tags=["validation"])


class FraudIn(BaseModel):
    ownership_change_count:  float = 1
    price_deviation_pct:     float = 5
    same_party_transactions: float = 0
    transaction_age_days:    float = 365
    doc_size_kb:             float = 200
    party_frequency:         float = 0.2


class NLPIn(BaseModel):
    deed_text: str
    parcel_id: Optional[str] = None
    seller_name: Optional[str] = None
    buyer_name: Optional[str] = None


class VisionIn(BaseModel):
    image_b64: str  # base64 (data url ok)


class CombinedIn(BaseModel):
    features:    Dict[str, float] = Field(default_factory=dict)
    deed_text:   str = ""
    parcel_id:   Optional[str] = None
    seller_name: Optional[str] = None
    buyer_name:  Optional[str] = None
    image_b64:   Optional[str] = None


class ExplainIn(BaseModel):
    features: Dict[str, float] = Field(default_factory=dict)


@router.post("/fraud-detection")
def fraud(body: FraudIn, user=Depends(get_current_user)):
    pred = fraud_detector.predict(body.dict())
    return {
        "risk_score":          pred.risk_score,
        "is_fraud":            pred.is_fraud,
        "confidence":          pred.confidence,
        "feature_importances": pred.feature_importances,
    }


@router.post("/nlp-analysis")
def nlp(body: NLPIn, user=Depends(get_current_user)):
    res = nlp_analyzer.analyze(body.deed_text, body.parcel_id, body.seller_name, body.buyer_name)
    return {
        "is_valid":  res.is_valid,
        "risk_score": res.risk_score,
        "flags":     res.flags,
        "entities":  res.entities,
        "confidence": res.confidence,
    }


@router.post("/computer-vision")
def vision(body: VisionIn, user=Depends(get_current_user)):
    res = vision_analyzer.analyze(body.image_b64)
    return {
        "is_valid":         res.is_valid,
        "tampering_score":  res.tampering_score,
        "quality_score":    res.quality_score,
        "flags":            res.flags,
        "width":            res.width,
        "height":           res.height,
        "laplacian_variance": res.laplacian_variance,
    }


@router.post("/combined")
async def combined(body: CombinedIn, user=Depends(get_current_user)):
    payload: Dict[str, Any] = {
        "features":       body.features,
        "deed_text":      body.deed_text,
        "parcel_id":      body.parcel_id,
        "seller_name":    body.seller_name,
        "buyer_name":     body.buyer_name,
        "site_map_image": body.image_b64,
    }
    report = await combined_validator.validate(payload)
    return report.__dict__


@router.post("/explain")
def explain(body: ExplainIn, user=Depends(get_current_user)):
    e = explainer.explain_fraud(body.features)
    return {
        "shap_values":  e.shap_values,
        "top_reasons":  e.top_reasons,
        "lime_segments": e.lime_segments,
    }
