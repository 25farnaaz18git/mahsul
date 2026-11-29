"""
maḥṣūl — Weather API
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask import Blueprint, g, jsonify, request

from app.core.firebase_auth import require_auth, require_farm_access
from app.database.connection import db
from app.database.models import Farm, WeatherSnapshot
from app.services.weather_service import get_forecast

weather_bp = Blueprint("weather", __name__)


@weather_bp.get("/weather")
@require_auth
@require_farm_access
def get_weather():
    farm_id = request.args.get("farm_id")
    farm = db.session.query(Farm).filter_by(id=farm_id, is_active=True).first()
    if not farm:
        return jsonify({"error": {"code": "not_found", "message": "Farm not found"}, "meta": {}}), 404

    if farm.latitude is None or farm.longitude is None:
        return jsonify({
            "data": {"status": "unavailable", "message": "Farm coordinates not set"},
            "meta": {"request_id": str(uuid.uuid4())},
        }), 200

    forecast = get_forecast(float(farm.latitude), float(farm.longitude))

    snap = WeatherSnapshot(
        farm_id=farm_id,
        issued_at=datetime.now(timezone.utc),
        valid_at=datetime.now(timezone.utc),
        provider="open-meteo",
        payload=forecast,
        latitude=float(farm.latitude),
        longitude=float(farm.longitude),
    )
    db.session.add(snap)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()

    return jsonify({
        "data": {
            "forecast": forecast,
            "disclaimer": "Outdoor weather only. Not a greenhouse or reservoir measurement.",
            "latitude": float(farm.latitude),
            "longitude": float(farm.longitude),
        },
        "meta": {"request_id": str(uuid.uuid4())},
    })
