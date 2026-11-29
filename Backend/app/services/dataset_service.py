"""
maḥṣūl — Dataset export service
"""
from __future__ import annotations
from typing import Optional
from app.database.connection import db
from app.database.models import Observation


def export_observations_csv(farm_id: str, cycle_id: Optional[str] = None) -> str:
    """Export confirmed observations from DB records."""
    q = db.session.query(Observation).filter_by(farm_id=farm_id)
    if cycle_id:
        q = q.filter(Observation.cycle_id == cycle_id)
    obs = q.order_by(Observation.observed_at.asc()).all()
    rows = [["observed_at", "parameter", "value", "unit", "scope", "source_type", "quality_state"]]
    for o in obs:
        rows.append([
            o.observed_at.isoformat() if o.observed_at else "",
            o.parameter or "",
            str(float(o.value_num)) if o.value_num is not None else "",
            o.unit or "",
            o.scope or "",
            o.source_type or "",
            o.quality_state or "",
        ])
    return "\n".join(",".join(r) for r in rows)
