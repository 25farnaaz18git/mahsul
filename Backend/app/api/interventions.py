"""
maḥṣūl — Interventions & Harvests API (Closed-loop tracking)
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask import Blueprint, g, jsonify, request

from app.core.firebase_auth import require_auth, require_farm_access
from app.database.connection import db
from app.database.models import Harvest, Intervention, InterventionOutcome
from app.services.auth_service import check_farm_access

interventions_bp = Blueprint("interventions", __name__)


def _r(data, status=200):
    return jsonify({"data": data, "meta": {"request_id": str(uuid.uuid4())}}), status


@interventions_bp.post("/interventions")
@require_auth
@require_farm_access
def create_intervention():
    body = request.get_json(silent=True) or {}
    farm_id = body.get("farm_id")

    applied_at = datetime.now(timezone.utc)
    if body.get("applied_at"):
        try:
            applied_at = datetime.fromisoformat(str(body["applied_at"]).replace("Z", "+00:00"))
        except ValueError:
            pass

    intervention = Intervention(
        farm_id=farm_id,
        cycle_id=body.get("cycle_id"),
        recommendation_id=body.get("recommendation_id"),
        action_code=body.get("action_code", "manual_action"),
        applied_at=applied_at,
        details_json=body.get("details"),
        status=body.get("status", "applied"),
    )
    db.session.add(intervention)
    db.session.commit()
    return _r({"id": intervention.id, "status": intervention.status}, 201)


@interventions_bp.get("/interventions")
@require_auth
@require_farm_access
def list_interventions():
    farm_id = request.args.get("farm_id")
    cycle_id = request.args.get("cycle_id")
    q = db.session.query(Intervention).filter_by(farm_id=farm_id)
    if cycle_id:
        q = q.filter(Intervention.cycle_id == cycle_id)
    interventions = q.order_by(Intervention.applied_at.desc()).all()
    return _r([{
        "id": i.id,
        "action_code": i.action_code,
        "applied_at": i.applied_at.isoformat(),
        "status": i.status,
        "details": i.details_json,
    } for i in interventions])


@interventions_bp.post("/interventions/<intervention_id>/outcomes")
@require_auth
def record_outcome(intervention_id: str):
    intervention = db.session.query(Intervention).filter_by(id=intervention_id).first()
    if not intervention:
        return jsonify({"error": {"code": "not_found", "message": "Intervention not found"}, "meta": {}}), 404
    if g.user.role != "administrator" and not check_farm_access(g.user.id, intervention.farm_id):
        return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403

    body = request.get_json(silent=True) or {}
    outcome = InterventionOutcome(
        intervention_id=intervention_id,
        assessed_at=datetime.now(timezone.utc),
        metric=body.get("metric"),
        before_value=body.get("before_value"),
        after_value=body.get("after_value"),
        confounders_json=body.get("confounders"),
        status="association_only",
    )
    db.session.add(outcome)
    db.session.commit()
    return _r({"id": outcome.id, "status": outcome.status}, 201)


@interventions_bp.post("/harvests")
@require_auth
@require_farm_access
def record_harvest():
    body = request.get_json(silent=True) or {}
    farm_id = body.get("farm_id")
    cycle_id = body.get("cycle_id")
    if not cycle_id:
        return jsonify({"error": {"code": "validation_error", "message": "cycle_id required"}, "meta": {}}), 422

    harvest = Harvest(
        cycle_id=cycle_id,
        farm_id=farm_id,
        harvested_at=datetime.now(timezone.utc),
        marketable_kg=body.get("marketable_kg"),
        total_kg=body.get("total_kg"),
        harvested_count=body.get("harvested_count"),
        scope=body.get("scope"),
        notes=body.get("notes"),
        data_mode="live",
    )
    db.session.add(harvest)
    db.session.commit()
    return _r({"id": harvest.id}, 201)
