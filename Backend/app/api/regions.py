"""
maḥṣūl — Regional intelligence API (GeoSense AI, Water DNA, Climate Time Machine, Atlas, CropMatch)
"""
from __future__ import annotations

import uuid
from datetime import datetime

from flask import Blueprint, jsonify, request

from app.core.firebase_auth import require_auth
from app.database.connection import db
from app.database.models import Region, RegionalAirQuality, RegionalClimate, RegionalLocation, WaterSourceProfile
from app.engines.geosense import (
    compare_regions,
    get_atlas_layer,
    get_regional_profile,
    match_crops_for_location,
    replay_climate,
    simulate_relocation,
)

regions_bp = Blueprint("regions", __name__)


def _r(data, status=200):
    return jsonify({"data": data, "meta": {"request_id": str(uuid.uuid4())}}), status


@regions_bp.get("/regions")
def list_regions():
    regions = db.session.query(Region).filter_by(country="SA").all()
    result = []
    for r in regions:
        locs = [{
            "id": l.id,
            "city": l.city,
            "city_ar": l.city_ar,
            "latitude": float(l.latitude),
            "longitude": float(l.longitude),
            "elevation_m": float(l.elevation_m) if l.elevation_m is not None else None,
        } for l in r.locations]
        result.append({
            "id": r.id,
            "name": r.name,
            "name_ar": r.name_ar,
            "country": r.country,
            "admin_code": r.admin_code,
            "cities": locs,
        })
    return _r(result)


@regions_bp.get("/regions/<region_id>/profile")
def get_region_profile_endpoint(region_id: str):
    location_id = request.args.get("location_id")
    from_dt = request.args.get("from", "2016-01-01")
    to_dt = request.args.get("to", "2025-12-31")
    return _r(get_regional_profile(region_id, location_id, from_dt, to_dt))


@regions_bp.get("/regions/<region_id>/climate")
def get_region_climate(region_id: str):
    location_id = request.args.get("location_id")
    metric = request.args.get("metric")
    from_dt = request.args.get("from")
    to_dt = request.args.get("to")

    q = db.session.query(RegionalClimate).join(
        RegionalLocation, RegionalClimate.location_id == RegionalLocation.id
    ).filter(RegionalLocation.region_id == region_id)
    if location_id:
        q = q.filter(RegionalClimate.location_id == location_id)
    if metric:
        q = q.filter(RegionalClimate.metric == metric)
    if from_dt:
        q = q.filter(RegionalClimate.at >= datetime.fromisoformat(from_dt))
    if to_dt:
        q = q.filter(RegionalClimate.at <= datetime.fromisoformat(to_dt))

    obs = q.order_by(RegionalClimate.at).limit(5000).all()
    return _r({
        "region_id": region_id,
        "observations": [
            {
                "at": o.at.isoformat(),
                "metric": o.metric,
                "value": float(o.value) if o.value is not None else None,
                "unit": o.unit,
                "quality": o.quality,
            }
            for o in obs
        ],
        "source": "NASA POWER / Open-Meteo historical archive",
        "disclaimer": "Outdoor regional climate. Not a greenhouse measurement.",
    })


@regions_bp.get("/regions/<region_id>/water-quality")
def get_region_water_quality(region_id: str):
    source_type = request.args.get("source_type")
    q = db.session.query(WaterSourceProfile).join(
        RegionalLocation, WaterSourceProfile.location_id == RegionalLocation.id
    ).filter(RegionalLocation.region_id == region_id)
    if source_type:
        q = q.filter(WaterSourceProfile.source_type == source_type)
    profiles = q.all()
    return _r({
        "region_id": region_id,
        "parameters": [
            {
                "location_id": p.location_id,
                "source_type": p.source_type,
                "parameter": p.parameter,
                "value": float(p.value) if p.value is not None else None,
                "min_value": float(p.min_value) if p.min_value is not None else None,
                "max_value": float(p.max_value) if p.max_value is not None else None,
                "unit": p.unit,
                "basis": p.basis,
                "sample_count": p.sample_count,
                "sample_date": p.sample_date.isoformat() if p.sample_date else None,
            }
            for p in profiles
        ],
        "limitations": [
            "Regional water chemistry is a published research reference, not an individual farm measurement.",
            "Farm reservoir chemistry must be measured directly.",
        ],
    })


@regions_bp.get("/regions/<region_id>/air-quality")
def get_region_air_quality(region_id: str):
    q = db.session.query(RegionalAirQuality).join(
        RegionalLocation, RegionalAirQuality.location_id == RegionalLocation.id
    ).filter(RegionalLocation.region_id == region_id).order_by(
        RegionalAirQuality.at.desc()
    ).limit(1000).all()
    return _r({
        "region_id": region_id,
        "air_quality": [
            {
                "at": o.at.isoformat(),
                "metric": o.metric,
                "value": float(o.value) if o.value is not None else None,
                "unit": o.unit,
            }
            for o in q
        ],
        "note": "Air does not have a conventional pH measurement. Showing PM2.5, PM10, ozone, NO2, SO2, and dust.",
    })


@regions_bp.get("/atlas/layers")
def get_atlas_layers():
    layer = request.args.get("layer", "climate")
    period = request.args.get("period")
    return _r(get_atlas_layer(layer, period))


@regions_bp.post("/regions/compare")
def compare_regions_endpoint():
    body = request.get_json(silent=True) or {}
    return _r(compare_regions(
        body.get("location_ids", []),
        body.get("period"),
        body.get("crop"),
        body.get("system"),
    ))


@regions_bp.post("/geotwin/simulate")
@require_auth
def geotwin_simulate():
    body = request.get_json(silent=True) or {}
    return _r(simulate_relocation(body))


@regions_bp.post("/climate/simulate")
def climate_simulate():
    body = request.get_json(silent=True) or {}
    return _r(replay_climate(
        body.get("location_id"),
        body.get("year"),
        body.get("month"),
        body.get("crop", "lettuce"),
    ))


@regions_bp.post("/crops/match")
def crop_match_endpoint():
    body = request.get_json(silent=True) or {}
    return _r(match_crops_for_location(body))
