"""
maḥṣūl — GrowthSense AI Engine
Crop-specific and growth-stage-specific growing requirements.
"""
from __future__ import annotations

from typing import Optional

from app.database.connection import db
from app.database.models import CropProfile


def get_crop_targets(
    crop: str,
    system_type: Optional[str] = "hydroponics",
    stage: Optional[str] = None,
) -> dict[str, dict]:
    """
    Retrieve sourced min/target/max ranges for a crop & system.
    Falls back to general stage if stage-specific profile is unavailable.
    """
    q = db.session.query(CropProfile).filter(CropProfile.crop == crop.lower().strip())
    if system_type and system_type != "unknown":
        q = q.filter(
            (CropProfile.system_type == system_type) | (CropProfile.system_type.is_(None))
        )
    rows = q.all()

    targets: dict[str, dict] = {}
    for r in rows:
        # Prefer stage-specific over general
        if stage and r.stage and r.stage.lower() == stage.lower():
            targets[r.parameter] = _to_dict(r)
        elif r.parameter not in targets and (not r.stage or r.stage == "general"):
            targets[r.parameter] = _to_dict(r)

    return targets


def _to_dict(r: CropProfile) -> dict:
    return {
        "parameter": r.parameter,
        "min": float(r.min_value) if r.min_value is not None else None,
        "target": float(r.target_value) if r.target_value is not None else None,
        "max": float(r.max_value) if r.max_value is not None else None,
        "unit": r.unit,
        "stage": r.stage or "general",
        "source_url": r.source_url,
        "source_note": r.source_note,
    }
