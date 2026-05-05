"""Land submission, listing, verification, audit."""
from __future__ import annotations

import base64
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.ai import combined_validator
from backend.blockchain import ethereum_client, fabric_client, ipfs_client, merkle
from backend.models.database import get_db
from backend.models.land_record import LandRecord
from backend.utils.auth import get_current_user, require_role

log = logging.getLogger("land_routes")

router = APIRouter(prefix="/api/land", tags=["land"])


# ---------------------------------------------------------------------------
# Merkle batcher with on-full Ethereum anchor callback
# ---------------------------------------------------------------------------
def _on_batch_full(batch: List[str], root: str) -> None:
    eth = ethereum_client.get_client()
    log.info("Merkle batch full (%d txs) root=%s -> Ethereum anchor",
             len(batch), root)
    # We anchor the FIRST parcel of the batch as the indexed key plus the
    # merkle root containing all 5. Each parcel additionally got its own
    # individual anchor when it was submitted.
    eth.anchor_record(
        parcel_id=batch[0],
        fabric_tx_hash=batch[0],
        ipfs_cid="batch",
        risk_score=0.0,
        merkle_root=root,
    )

_BATCHER = merkle.MerkleBatcher(batch_size=5, on_full=_on_batch_full)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class SubmitIn(BaseModel):
    parcel_id:      str
    seller_name:    str
    buyer_name:     str
    location:       str
    property_value: float
    deed_text:      str
    site_map_b64:   Optional[str] = None
    features:       Dict[str, float] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Submit pipeline
# ---------------------------------------------------------------------------
@router.post("/submit")
async def submit(body: SubmitIn, user=Depends(get_current_user),
                 db: Session = Depends(get_db)):
    t_start = datetime.utcnow()

    # 1. AI validation
    payload: Dict[str, Any] = {
        "features":       body.features,
        "deed_text":      body.deed_text,
        "parcel_id":      body.parcel_id,
        "seller_name":    body.seller_name,
        "buyer_name":     body.buyer_name,
        "site_map_image": body.site_map_b64,
    }
    report = await combined_validator.validate(payload)

    # 2. If rejected, persist + return early
    if not report.approved:
        rec = LandRecord(
            parcel_id      = body.parcel_id,
            submitter_user_id = user.id,
            seller_name    = body.seller_name,
            buyer_name     = body.buyer_name,
            location       = body.location,
            property_value = body.property_value,
            approved       = False,
            risk_score     = report.combined_risk,
            fraud_score    = report.fraud["risk_score"],
            nlp_score      = report.nlp["risk_score"],
            vision_score   = report.vision["tampering_score"],
            decision_reason = report.decision_reason,
            flags          = {"nlp": report.nlp["flags"], "vision": report.vision["flags"]},
            explanation    = report.explanation,
            submitted_at   = t_start,
        )
        db.add(rec); db.commit(); db.refresh(rec)
        return {
            "status": "rejected",
            "report": report.__dict__,
            "record": rec.to_dict(),
        }

    # 3. Approved -> upload to IPFS
    ipfs = ipfs_client.get_client()
    deed_cid = ipfs.add_json({
        "parcel_id": body.parcel_id,
        "seller":    body.seller_name,
        "buyer":     body.buyer_name,
        "deed_text": body.deed_text,
        "value":     body.property_value,
        "submitted_at": t_start.isoformat(),
    })
    site_cid = ""
    if body.site_map_b64:
        try:
            raw = base64.b64decode(body.site_map_b64.split(",")[-1])
            site_cid = ipfs.add_file(raw, f"{body.parcel_id}_sitemap.png")
        except Exception as e:                  # pragma: no cover
            log.warning("Failed to upload site map to IPFS: %s", e)

    # 4. Fabric chaincode invoke RegisterParcel
    fab = fabric_client.get_client()
    fabric_tx = fab.invoke_chaincode("RegisterParcel", [
        body.parcel_id,
        user.did,
        body.location,
        f"{body.property_value:.2f}",
        deed_cid,
        f"{report.combined_risk:.4f}",
        "",  # fabricTxId placeholder; chaincode returns its own ctx.GetStub().GetTxID()
    ])
    t_fabric = datetime.utcnow()

    # 5. Add to Merkle batch (may trigger Ethereum anchor)
    merkle_root = _BATCHER.add(fabric_tx)

    # 6. Per-parcel Ethereum anchor (always)
    eth = ethereum_client.get_client()
    eth_tx = eth.anchor_record(
        parcel_id=body.parcel_id,
        fabric_tx_hash=fabric_tx,
        ipfs_cid=deed_cid,
        risk_score=report.combined_risk,
        merkle_root=merkle_root or "",
    )
    t_eth = datetime.utcnow()

    # 7. Persist to Postgres
    rec = LandRecord(
        parcel_id      = body.parcel_id,
        submitter_user_id = user.id,
        seller_name    = body.seller_name,
        buyer_name     = body.buyer_name,
        location       = body.location,
        property_value = body.property_value,
        approved       = True,
        risk_score     = report.combined_risk,
        fraud_score    = report.fraud["risk_score"],
        nlp_score      = report.nlp["risk_score"],
        vision_score   = report.vision["tampering_score"],
        decision_reason = report.decision_reason,
        flags          = {"nlp": report.nlp["flags"], "vision": report.vision["flags"]},
        explanation    = report.explanation,
        deed_ipfs_cid  = deed_cid,
        site_map_ipfs_cid = site_cid,
        fabric_tx_hash = fabric_tx,
        eth_anchor_tx  = eth_tx,
        merkle_root    = merkle_root or "",
        anchored       = True,
        submitted_at   = t_start,
        fabric_committed_at = t_fabric,
        eth_anchored_at  = t_eth,
    )
    db.add(rec); db.commit(); db.refresh(rec)

    return {
        "status":  "approved",
        "report":  report.__dict__,
        "record":  rec.to_dict(),
        "ipfs":    {
            "deed_cid":       deed_cid,
            "site_map_cid":   site_cid,
            "deed_url":       ipfs.get_gateway_url(deed_cid),
            "site_map_url":   ipfs.get_gateway_url(site_cid) if site_cid else None,
        },
        "fabric_tx":  fabric_tx,
        "eth_tx":     eth_tx,
        "merkle_root": merkle_root,
        "timing_ms":  {
            "ai_validation_ms":  report.timing_ms.get("validation_total_ms", 0.0),
            "fabric_commit_ms":  (t_fabric - t_start).total_seconds() * 1000.0,
            "eth_anchor_ms":     (t_eth - t_fabric).total_seconds() * 1000.0,
            "total_ms":          (t_eth - t_start).total_seconds() * 1000.0,
        },
    }


# ---------------------------------------------------------------------------
# Listing / detail / verify / audit
# ---------------------------------------------------------------------------
@router.get("/records")
def list_records(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    status: Optional[str] = Query(None, description="approved|rejected"),
    min_risk: Optional[float] = None,
    max_risk: Optional[float] = None,
):
    q = db.query(LandRecord)
    if status == "approved":
        q = q.filter(LandRecord.approved == True)
    elif status == "rejected":
        q = q.filter(LandRecord.approved == False)
    if min_risk is not None:
        q = q.filter(LandRecord.risk_score >= min_risk)
    if max_risk is not None:
        q = q.filter(LandRecord.risk_score <= max_risk)
    total = q.count()
    rows = q.order_by(desc(LandRecord.submitted_at)).offset(skip).limit(limit).all()
    return {"total": total, "records": [r.to_dict() for r in rows]}


@router.get("/records/{record_id}")
def detail(record_id: int, db: Session = Depends(get_db),
           user=Depends(get_current_user)):
    rec = db.query(LandRecord).get(record_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="record not found")
    return rec.to_dict()


@router.get("/verify/{parcel_id}")
def verify(parcel_id: str, db: Session = Depends(get_db)):
    """Public endpoint - dual-chain verification."""
    rec = db.query(LandRecord).filter(LandRecord.parcel_id == parcel_id,
                                      LandRecord.approved == True).first()
    if rec is None:
        return {"verified": False, "reason": "no approved record for this parcel"}

    fab = fabric_client.get_client()
    eth = ethereum_client.get_client()

    fabric_data = fab.query_chaincode("GetParcel", [parcel_id])
    eth_exists = eth.verify_on_chain(parcel_id)
    eth_record = eth.get_anchored_record(parcel_id) or {}

    return {
        "verified":      bool(fabric_data) and eth_exists,
        "fabric": {
            "exists": bool(fabric_data),
            "data":   fabric_data,
            "tx":     rec.fabric_tx_hash,
        },
        "ethereum": {
            "exists": eth_exists,
            "record": eth_record,
            "tx":     rec.eth_anchor_tx,
        },
        "ipfs": {
            "deed_cid":     rec.deed_ipfs_cid,
            "site_map_cid": rec.site_map_ipfs_cid,
        },
        "anchored_at": rec.eth_anchored_at.isoformat() if rec.eth_anchored_at else None,
    }


@router.get("/audit", dependencies=[Depends(require_role("auditor", "admin"))])
def audit_log(db: Session = Depends(get_db),
              skip: int = 0, limit: int = 500):
    rows = (db.query(LandRecord)
            .order_by(desc(LandRecord.submitted_at))
            .offset(skip).limit(limit).all())
    return {"records": [r.to_dict() for r in rows]}
