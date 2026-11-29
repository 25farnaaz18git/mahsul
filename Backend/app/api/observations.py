"""
maḥṣūl — Observations API (manual data entry)
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask import Blueprint, g, jsonify, request

from app.core.firebase_auth import require_auth, require_farm_access
from app.database.connection import db
from app.database.models import Observation, ObservationDraft, ResourceEvent
from app.services.validation_service import validate_and_normalize_observation

obs_bp = Blueprint("observations", __name__)


def _r(data, meta=None, status=200):
    return jsonify({"data": data, "meta": meta or {"request_id": str(uuid.uuid4())}}), status


def _err(code, msg, status=400):
    return jsonify({"error": {"code": code, "message": msg}, "meta": {}}), status


@obs_bp.post("/observations")
@require_auth
@require_farm_access
def create_observation():
    """
    Create a confirmed manual observation.
    Accepts a list of observation dicts or a single observation.
    Also accepts resource_events list for water/nutrient tracking.
    """
    user = g.user
    body = request.get_json(silent=True) or {}
    farm_id = body.get("farm_id")
    cycle_id = body.get("cycle_id")
    observations = body.get("observations", [])
    resource_events = body.get("resource_events", [])

    if not farm_id:
        return _err("validation_error", "farm_id required", 422)

    created_obs = []
    validation_errors = []

    for raw_obs in observations:
        try:
            normalized = validate_and_normalize_observation(raw_obs)
            obs = Observation(
                farm_id=farm_id,
                cycle_id=cycle_id,
                zone_id=body.get("zone_id"),
                observed_at=datetime.fromisoformat(normalized["observed_at"]),
                parameter=normalized["parameter"],
                value_num=normalized.get("value_num"),
                value_text=normalized.get("value_text"),
                unit=normalized.get("unit"),
                scope=normalized.get("scope"),
                source_type=normalized.get("source_type", "measured"),
                quality_state="confirmed",
                data_mode="live",
                original_value=normalized.get("original_value"),
                original_unit=normalized.get("original_unit"),
                confirmed_by=user.id,
            )
            db.session.add(obs)
            created_obs.append(obs)
        except Exception as exc:
            validation_errors.append({"raw": raw_obs, "error": str(exc)})

    for rev in resource_events:
        try:
            occurred_at_str = rev.get("occurred_at") or body.get("observed_at")
            re = ResourceEvent(
                farm_id=farm_id,
                cycle_id=cycle_id,
                occurred_at=datetime.fromisoformat(occurred_at_str),
                event_type=rev["event_type"],
                volume_l=rev.get("volume_l"),
                mass_g=rev.get("mass_g"),
                element=rev.get("element"),
                product_name=rev.get("product_name"),
                cost=rev.get("cost"),
                currency=rev.get("currency", "SAR"),
                data_mode="live",
            )
            db.session.add(re)
        except Exception as exc:
            validation_errors.append({"raw": rev, "error": str(exc)})

    if validation_errors and not created_obs:
        db.session.rollback()
        return _err("validation_error", "All observations failed validation", 422)

    db.session.commit()
    from app.services.gemini_manager import gemini_manager
    gemini_manager.invalidate_farm_cache(farm_id)

    return _r({
        "created": len(created_obs),
        "validation_errors": validation_errors,
        "observation_ids": [o.id for o in created_obs],
    }, status=201)


@obs_bp.get("/observations")
@require_auth
@require_farm_access
def list_observations():
    """Get confirmed observations for a farm/cycle."""
    farm_id = request.args.get("farm_id")
    cycle_id = request.args.get("cycle_id")
    from_dt = request.args.get("from")
    to_dt = request.args.get("to")
    metric = request.args.get("metric")

    if not farm_id:
        return _err("validation_error", "farm_id required", 422)

    q = db.session.query(Observation).filter_by(farm_id=farm_id)
    if cycle_id:
        q = q.filter(Observation.cycle_id == cycle_id)
    if metric:
        q = q.filter(Observation.parameter == metric)
    if from_dt:
        q = q.filter(Observation.observed_at >= datetime.fromisoformat(from_dt))
    if to_dt:
        q = q.filter(Observation.observed_at <= datetime.fromisoformat(to_dt))

    obs = q.order_by(Observation.observed_at.desc()).limit(500).all()
    return _r([_obs_dict(o) for o in obs])


@obs_bp.patch("/observations/<obs_id>")
@require_auth
def update_observation(obs_id: str):
    """Correct an existing observation (creates superseding record)."""
    user = g.user
    obs = db.session.query(Observation).filter_by(id=obs_id).first()
    if not obs:
        return _err("not_found", "Observation not found", 404)

    from app.services.auth_service import check_farm_access
    if not check_farm_access(user.id, obs.farm_id):
        return _err("forbidden", "Access denied", 403)

    body = request.get_json(silent=True) or {}
    # Create a new corrected observation superseding the old one
    new_obs = Observation(
        farm_id=obs.farm_id,
        cycle_id=obs.cycle_id,
        zone_id=obs.zone_id,
        observed_at=obs.observed_at,
        parameter=obs.parameter,
        value_num=body.get("value_num", obs.value_num),
        value_text=body.get("value_text", obs.value_text),
        unit=body.get("unit", obs.unit),
        scope=obs.scope,
        source_type="measured",
        quality_state="confirmed",
        data_mode=obs.data_mode,
        confirmed_by=user.id,
        supersedes_id=obs.id,
    )
    db.session.add(new_obs)
    obs.quality_state = "stale"
    db.session.commit()
    from app.services.gemini_manager import gemini_manager
    gemini_manager.invalidate_farm_cache(farm_id)

    return _r(_obs_dict(new_obs))


# --- Drafts ----------------------------------------------------------------

@obs_bp.patch("/drafts/<draft_id>")
@require_auth
def update_draft(draft_id: str):
    """Update extracted draft before confirmation."""
    user = g.user
    draft = db.session.query(ObservationDraft).filter_by(id=draft_id).first()
    if not draft:
        return _err("not_found", "Draft not found", 404)

    from app.services.auth_service import check_farm_access
    if not check_farm_access(user.id, draft.farm_id):
        return _err("forbidden", "Access denied", 403)

    body = request.get_json(silent=True) or {}
    if "extraction_json" in body:
        draft.extraction_json = body["extraction_json"]
    draft.review_state = "edited"
    db.session.commit()
    from app.services.gemini_manager import gemini_manager
    gemini_manager.invalidate_farm_cache(farm_id)
    return _r({"id": draft.id, "review_state": draft.review_state})


@obs_bp.post("/drafts/<draft_id>/confirm")
@require_auth
def confirm_draft(draft_id: str):
    """Confirm an observation draft, creating canonical observations."""
    user = g.user
    body = request.get_json(silent=True) or {}
    idempotency_key = body.get("idempotency_key")

    draft = db.session.query(ObservationDraft).filter_by(id=draft_id).first()
    if not draft:
        return _err("not_found", "Draft not found", 404)

    from app.services.auth_service import check_farm_access
    if not check_farm_access(user.id, draft.farm_id):
        return _err("forbidden", "Access denied", 403)

    if draft.review_state == "confirmed":
        return _r({"message": "Already confirmed", "draft_id": draft_id})

    extraction = draft.extraction_json or {}
    created_ids = []

    for obs_data in extraction.get("observations", []):
        try:
            normalized = validate_and_normalize_observation(obs_data)
            obs = Observation(
                farm_id=draft.farm_id,
                cycle_id=draft.cycle_id,
                observed_at=datetime.fromisoformat(normalized["observed_at"]),
                parameter=normalized["parameter"],
                value_num=normalized.get("value_num"),
                unit=normalized.get("unit"),
                scope=normalized.get("scope"),
                source_type=normalized.get("source_type", "reported"),
                quality_state="confirmed",
                data_mode="live",
                confirmed_by=user.id,
            )
            db.session.add(obs)
            created_ids.append(obs.id)
        except Exception:
            pass

    draft.review_state = "confirmed"
    db.session.commit()
    from app.services.gemini_manager import gemini_manager
    gemini_manager.invalidate_farm_cache(farm_id)

    return _r({"confirmed_observations": len(created_ids), "ids": created_ids})


def _obs_dict(o: Observation) -> dict:
    return {
        "id": o.id,
        "farm_id": o.farm_id,
        "cycle_id": o.cycle_id,
        "observed_at": o.observed_at.isoformat() if o.observed_at else None,
        "parameter": o.parameter,
        "value_num": float(o.value_num) if o.value_num is not None else None,
        "value_text": o.value_text,
        "unit": o.unit,
        "scope": o.scope,
        "source_type": o.source_type,
        "quality_state": o.quality_state,
        "data_mode": o.data_mode,
    }
