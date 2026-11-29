"""
maḥṣūl — Predictions API (YieldSense AI)
"""
from __future__ import annotations

import uuid

from flask import Blueprint, jsonify, request

from app.core.firebase_auth import require_auth, require_farm_access
from app.engines.yieldsense import estimate_yield

predictions_bp = Blueprint("predictions", __name__)


@predictions_bp.post("/predictions/yield")
@require_auth
@require_farm_access
def predict_yield():
    body = request.get_json(silent=True) or {}
    farm_id = body.get("farm_id")
    cycle_id = body.get("cycle_id")
    result = estimate_yield(farm_id, cycle_id)
    return jsonify({"data": result, "meta": {"request_id": str(uuid.uuid4())}})
