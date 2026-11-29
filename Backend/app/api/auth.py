"""
maḥṣūl — Auth API (profile endpoints)
Firebase handles authentication. Flask provides profile management.
"""
from __future__ import annotations

import uuid
from flask import Blueprint, g, jsonify, request

from app.core.firebase_auth import require_auth
from app.database.connection import db
from app.database.models import Profile, FarmMember

auth_bp = Blueprint("auth", __name__)


def _response(data, meta=None, status=200):
    return jsonify({"data": data, "meta": meta or {"request_id": str(uuid.uuid4())}}), status


@auth_bp.get("/me")
@require_auth
def get_me():
    """Return the authenticated user's profile."""
    user: Profile = g.user
    if user is None:
        return jsonify({"error": {"code": "not_found", "message": "Profile not found"}, "meta": {}}), 404
    return _response(_profile_to_dict(user))


@auth_bp.patch("/me")
@require_auth
def update_me():
    """Update allowed profile fields."""
    user: Profile = g.user
    if user is None:
        return jsonify({"error": {"code": "not_found", "message": "Profile not found"}, "meta": {}}), 404

    body = request.get_json(silent=True) or {}

    # Allowed fields — role NOT included; users cannot self-assign roles
    allowed = ["full_name", "preferred_language", "country", "region", "city", "timezone",
                "consent_data_use", "consent_model_training"]

    for field in allowed:
        if field in body:
            setattr(user, field, body[field])

    db.session.commit()
    return _response(_profile_to_dict(user))


def _profile_to_dict(user: Profile) -> dict:
    return {
        "id": user.id,
        "firebase_uid": user.firebase_uid,
        "full_name": user.full_name,
        "email": user.email,
        "email_verified": user.email_verified,
        "preferred_language": user.preferred_language,
        "role": user.role,
        "country": user.country,
        "region": user.region,
        "city": user.city,
        "timezone": user.timezone,
        "consent_data_use": user.consent_data_use,
        "consent_model_training": user.consent_model_training,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "updated_at": user.updated_at.isoformat() if user.updated_at else None,
    }
