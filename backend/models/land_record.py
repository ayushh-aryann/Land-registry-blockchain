from datetime import datetime
from sqlalchemy import (
    Boolean, Column, DateTime, Float, Integer, JSON, String, Text,
)

from .database import Base


class LandRecord(Base):
    __tablename__ = "land_records"

    id              = Column(Integer, primary_key=True, index=True)

    # Identification
    parcel_id       = Column(String(64), nullable=False, index=True)
    submitter_user_id = Column(Integer, nullable=False, index=True)
    seller_name     = Column(String(128))
    buyer_name      = Column(String(128))
    location        = Column(String(256))
    property_value  = Column(Float)

    # AI validation
    approved        = Column(Boolean, default=False, index=True)
    risk_score      = Column(Float, default=0.0)
    fraud_score     = Column(Float, default=0.0)
    nlp_score       = Column(Float, default=0.0)
    vision_score    = Column(Float, default=0.0)
    decision_reason = Column(Text)
    flags           = Column(JSON)
    explanation     = Column(JSON)

    # Storage
    deed_ipfs_cid       = Column(String(128))
    site_map_ipfs_cid   = Column(String(128))

    # Blockchain
    fabric_tx_hash      = Column(String(128), index=True)
    eth_anchor_tx       = Column(String(128))
    merkle_root         = Column(String(128))
    anchored            = Column(Boolean, default=False)

    # Timing
    submitted_at        = Column(DateTime, default=datetime.utcnow, index=True)
    fabric_committed_at = Column(DateTime)
    eth_anchored_at     = Column(DateTime)

    def to_dict(self):
        return {
            "id": self.id,
            "parcel_id": self.parcel_id,
            "submitter_user_id": self.submitter_user_id,
            "seller_name": self.seller_name,
            "buyer_name":  self.buyer_name,
            "location": self.location,
            "property_value": self.property_value,
            "approved": self.approved,
            "risk_score": self.risk_score,
            "fraud_score": self.fraud_score,
            "nlp_score":   self.nlp_score,
            "vision_score": self.vision_score,
            "decision_reason": self.decision_reason,
            "flags": self.flags,
            "explanation": self.explanation,
            "deed_ipfs_cid":     self.deed_ipfs_cid,
            "site_map_ipfs_cid": self.site_map_ipfs_cid,
            "fabric_tx_hash":    self.fabric_tx_hash,
            "eth_anchor_tx":     self.eth_anchor_tx,
            "merkle_root":       self.merkle_root,
            "anchored":          self.anchored,
            "submitted_at":  self.submitted_at.isoformat() if self.submitted_at else None,
            "fabric_committed_at": self.fabric_committed_at.isoformat() if self.fabric_committed_at else None,
            "eth_anchored_at":  self.eth_anchored_at.isoformat() if self.eth_anchored_at else None,
        }
