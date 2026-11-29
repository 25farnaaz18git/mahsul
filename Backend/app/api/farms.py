"""
maḥṣūl — Farms API
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask import Blueprint, g, jsonify, request

from app.core.firebase_auth import require_auth, require_farm_access
from app.database.connection import db
from app.database.models import Farm, FarmMember, CropCycle, Zone, CropProfile

farms_bp = Blueprint("farms", __name__)


def _r(data, meta=None, status=200):
    return jsonify({"data": data, "meta": meta or {"request_id": str(uuid.uuid4())}}), status


def _err(code, msg, status=400):
    return jsonify({"error": {"code": code, "message": msg}, "meta": {}}), status


# ---- Farms ----------------------------------------------------------------

@farms_bp.get("/farms")
@require_auth
def list_farms():
    user = g.user
    memberships = db.session.query(FarmMember).filter_by(user_id=user.id).all()
    farm_ids = [m.farm_id for m in memberships]
    farms = db.session.query(Farm).filter(Farm.id.in_(farm_ids), Farm.is_active == True).all()
    return _r([_farm_dict(f) for f in farms])


@farms_bp.post("/farms")
@require_auth
def create_farm():
    user = g.user
    body = request.get_json(silent=True) or {}

    name = body.get("name", "").strip()
    if not name:
        return _err("validation_error", "Farm name is required", 422)

    raw_water = (body.get("water_source_type") or "unknown").strip().lower()
    valid_water = {"groundwater", "municipal", "desalinated", "ro_treated", "recycled", "rainwater", "other", "unknown"}
    water_source = raw_water if raw_water in valid_water else "other"

    farm = Farm(
        owner_id=user.id,
        name=name,
        country=body.get("country", "SA"),
        region=body.get("region"),
        city=body.get("city"),
        latitude=body.get("latitude"),
        longitude=body.get("longitude"),
        timezone=body.get("timezone", "Asia/Riyadh"),
        system_type=body.get("system_type", "hydroponics"),
        system_subtype=body.get("system_subtype"),
        water_source_type=water_source,
        water_treatment=body.get("water_treatment"),
        capacity_l=body.get("capacity_l"),
        area_m2=body.get("area_m2"),
        water_price_per_l=body.get("water_price_per_l"),
        currency=body.get("currency", "SAR"),
    )
    db.session.add(farm)
    db.session.flush()

    # Add owner as farm member
    member = FarmMember(farm_id=farm.id, user_id=user.id, role="owner")
    db.session.add(member)
    db.session.commit()

    return _r(_farm_dict(farm), status=201)


@farms_bp.get("/farms/<farm_id>")
@require_auth
@require_farm_access
def get_farm(farm_id: str):
    farm = db.session.query(Farm).filter_by(id=farm_id, is_active=True).first()
    if not farm:
        return _err("not_found", "Farm not found", 404)
    return _r(_farm_dict(farm))


@farms_bp.patch("/farms/<farm_id>")
@require_auth
@require_farm_access
def update_farm(farm_id: str):
    farm = db.session.query(Farm).filter_by(id=farm_id, is_active=True).first()
    if not farm:
        return _err("not_found", "Farm not found", 404)

    body = request.get_json(silent=True) or {}
    allowed = ["name", "region", "city", "latitude", "longitude", "timezone",
                "system_type", "system_subtype", "water_source_type", "water_treatment",
                "capacity_l", "area_m2", "water_price_per_l", "currency"]
    for field in allowed:
        if field in body:
            setattr(farm, field, body[field])

    db.session.commit()
    return _r(_farm_dict(farm))


# ---- Crop Cycles ----------------------------------------------------------

@farms_bp.get("/farms/<farm_id>/cycles")
@require_auth
@require_farm_access
def list_cycles(farm_id: str):
    cycles = db.session.query(CropCycle).filter_by(farm_id=farm_id).order_by(
        CropCycle.created_at.desc()
    ).all()
    return _r([_cycle_dict(c) for c in cycles])


@farms_bp.post("/farms/<farm_id>/cycles")
@require_auth
@require_farm_access
def create_cycle(farm_id: str):
    body = request.get_json(silent=True) or {}
    crop = body.get("crop", "").strip()
    if not crop:
        return _err("validation_error", "crop is required", 422)

    planted_at = None
    if body.get("planted_at"):
        try:
            planted_at = datetime.fromisoformat(body["planted_at"])
        except ValueError:
            return _err("validation_error", "Invalid planted_at date format", 422)

    cycle = CropCycle(
        farm_id=farm_id,
        zone_id=body.get("zone_id"),
        crop=crop,
        cultivar=body.get("cultivar"),
        plant_count=body.get("plant_count"),
        planted_at=planted_at,
        status="active",
    )
    db.session.add(cycle)
    db.session.commit()
    return _r(_cycle_dict(cycle), status=201)


# ---- Crop Profiles (reference data) ---------------------------------------

@farms_bp.get("/crop-profiles")
def get_crop_profiles():
    """Public endpoint: crop requirements reference data."""
    crop = request.args.get("crop")
    system = request.args.get("system")

    q = db.session.query(CropProfile)
    if crop:
        q = q.filter(CropProfile.crop == crop.lower())
    if system:
        q = q.filter(CropProfile.system_type == system)

    profiles = q.order_by(CropProfile.crop, CropProfile.parameter).all()
    return _r([_crop_profile_dict(p) for p in profiles])


# ---- Serializers ----------------------------------------------------------

def _farm_dict(f: Farm) -> dict:
    return {
        "id": f.id,
        "owner_id": f.owner_id,
        "name": f.name,
        "country": f.country,
        "region": f.region,
        "city": f.city,
        "latitude": float(f.latitude) if f.latitude is not None else None,
        "longitude": float(f.longitude) if f.longitude is not None else None,
        "timezone": f.timezone,
        "system_type": f.system_type,
        "system_subtype": f.system_subtype,
        "water_source_type": f.water_source_type,
        "water_treatment": f.water_treatment,
        "capacity_l": float(f.capacity_l) if f.capacity_l is not None else None,
        "area_m2": float(f.area_m2) if f.area_m2 is not None else None,
        "water_price_per_l": float(f.water_price_per_l) if f.water_price_per_l is not None else None,
        "currency": f.currency,
        "is_active": f.is_active,
        "created_at": f.created_at.isoformat() if f.created_at else None,
        "updated_at": f.updated_at.isoformat() if f.updated_at else None,
    }


def _cycle_dict(c: CropCycle) -> dict:
    return {
        "id": c.id,
        "farm_id": c.farm_id,
        "zone_id": c.zone_id,
        "crop": c.crop,
        "cultivar": c.cultivar,
        "plant_count": c.plant_count,
        "planted_at": c.planted_at.isoformat() if c.planted_at else None,
        "transplant_at": c.transplant_at.isoformat() if c.transplant_at else None,
        "expected_harvest_at": c.expected_harvest_at.isoformat() if c.expected_harvest_at else None,
        "status": c.status,
        "user_confirmed_stage": c.user_confirmed_stage,
        "created_at": c.created_at.isoformat() if c.created_at else None,
    }


def _crop_profile_dict(p: CropProfile) -> dict:
    return {
        "id": p.id,
        "crop": p.crop,
        "cultivar": p.cultivar,
        "system_type": p.system_type,
        "stage": p.stage,
        "parameter": p.parameter,
        "min_value": float(p.min_value) if p.min_value is not None else None,
        "target_value": float(p.target_value) if p.target_value is not None else None,
        "max_value": float(p.max_value) if p.max_value is not None else None,
        "unit": p.unit,
        "source_url": p.source_url,
        "source_note": p.source_note,
        "revision": p.revision,
    }
