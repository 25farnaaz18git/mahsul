"""
maḥṣūl — ML Model registry API
"""
from __future__ import annotations

import uuid

from flask import Blueprint, jsonify

from app.database.connection import db
from app.database.models import ModelRegistry

models_bp = Blueprint("models", __name__)


@models_bp.get("/models")
def list_models():
    models = db.session.query(ModelRegistry).filter_by(is_active=True).all()
    return jsonify({
        "data": [{
            "model_id": m.model_id,
            "version": m.version,
            "task": m.task,
            "system_type": m.system_type,
            "crop": m.crop,
            "supported_domain": m.supported_domain,
            "metrics_json": m.metrics_json,
            "validation_status": m.validation_status,
        } for m in models],
        "meta": {"request_id": str(uuid.uuid4())},
    })
