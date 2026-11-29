"""
maḥṣūl — Recommendations API (AgriCopilot)
"""
from __future__ import annotations

import uuid

from flask import Blueprint, jsonify, request

from app.core.firebase_auth import require_auth, require_farm_access
from app.database.connection import db
from app.database.models import Recommendation

recs_bp = Blueprint("recommendations", __name__)


@recs_bp.get("/recommendations")
@require_auth
@require_farm_access
def list_recommendations():
    farm_id = request.args.get("farm_id")
    cycle_id = request.args.get("cycle_id")
    q = db.session.query(Recommendation).filter_by(farm_id=farm_id, status="active")
    if cycle_id:
        q = q.filter(Recommendation.cycle_id == cycle_id)
    recs = q.order_by(Recommendation.created_at.desc()).all()
    return jsonify({
        "data": [{
            "id": r.id,
            "action_code": r.action_code,
            "action_text": r.action_text,
            "rationale": r.rationale,
            "prerequisites": r.prerequisites,
            "urgency": r.urgency,
            "source_urls": r.source_urls,
            "status": r.status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        } for r in recs],
        "meta": {"request_id": str(uuid.uuid4())},
    })
