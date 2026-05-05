"""Dashboard analytics: counts, trends, risk distribution."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.models.database import get_db
from backend.models.land_record import LandRecord
from backend.utils.auth import get_current_user

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), user=Depends(get_current_user)) -> Dict[str, Any]:
    total = db.query(LandRecord).count()
    approved = db.query(LandRecord).filter(LandRecord.approved == True).count()
    rejected = total - approved
    avg_risk = db.query(func.avg(LandRecord.risk_score)).scalar() or 0.0

    # Last 7 days submissions
    cutoff = datetime.utcnow() - timedelta(days=7)
    recent = (db.query(
        func.date(LandRecord.submitted_at).label("d"),
        func.count(LandRecord.id),
        func.sum(func.case((LandRecord.approved == True, 1), else_=0)),
    )
        .filter(LandRecord.submitted_at >= cutoff)
        .group_by(func.date(LandRecord.submitted_at))
        .all())
    series: List[Dict[str, Any]] = [
        {"date": str(d), "total": int(t or 0), "approved": int(a or 0), "rejected": int((t or 0) - (a or 0))}
        for d, t, a in recent
    ]

    # Risk distribution buckets
    buckets = {"low (<0.2)": 0, "medium (0.2-0.5)": 0, "high (>=0.5)": 0}
    for (rs,) in db.query(LandRecord.risk_score).all():
        if rs is None:
            continue
        if rs < 0.2:
            buckets["low (<0.2)"] += 1
        elif rs < 0.5:
            buckets["medium (0.2-0.5)"] += 1
        else:
            buckets["high (>=0.5)"] += 1

    # Recent records (latest 10)
    latest = (db.query(LandRecord)
              .order_by(LandRecord.submitted_at.desc())
              .limit(10).all())

    return {
        "total":     total,
        "approved":  approved,
        "rejected":  rejected,
        "avg_risk":  float(avg_risk),
        "approval_rate": (approved / total) if total else 0.0,
        "trend":     series,
        "risk_buckets": buckets,
        "recent":    [r.to_dict() for r in latest],
    }
