"""
maḥṣūl — GeoSense AI Engine
Consolidates regional climate, Water DNA, air quality / DustShield,
Climate Time Machine, Saudi Farm Opportunity Atlas, GeoTwin, and CropMatch.
"""
from __future__ import annotations

import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Optional

import pandas as pd
from sqlalchemy import func

from app.config import settings
from app.database.connection import db
from app.database.models import (
    CropProfile,
    Farm,
    Region,
    RegionalAirQuality,
    RegionalClimate,
    RegionalLocation,
    WaterSourceProfile,
)


@lru_cache(maxsize=1)
def _load_local_regional_eda() -> dict:
    p = Path(settings.data_path).parent / "reports" / "eda" / "saudi_regional_eda.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _load_eastern_groundwater() -> list[dict]:
    p = settings.data_path / "regional" / "eastern_province_groundwater_table1.csv"
    if not p.exists():
        return []
    df = pd.read_csv(p)
    out = []
    for _, row in df.iterrows():
        param = str(row.get("Parameters", "")).strip()
        if param in ("EC", "TDS"):
            out.append({
                "source_type": "groundwater",
                "parameter": param.lower(),
                "value": float(row["Mean"]),
                "min_value": float(row["Minimum"]),
                "max_value": float(row["Maximum"]),
                "unit": "µS/cm" if param == "EC" else "mg/L",
                "basis": "Nature Sci Rep 2024 (s41598-024-70610-4)",
            })
    return out


def get_regional_context(farm: Farm) -> Optional[dict]:
    """Attach regional environmental context to a farm without treating it as farm measurements."""
    loc = None
    if farm.location_id:
        loc = db.session.query(RegionalLocation).filter_by(id=farm.location_id).first()
    elif farm.city:
        loc = (
            db.session.query(RegionalLocation)
            .filter(func.lower(RegionalLocation.city) == farm.city.strip().lower())
            .first()
        )
    if not loc:
        # Fallback to staged regional EDA & water chemistry when DB locations are not seeded yet
        city_name = (farm.city or "").strip().title()
        eda = _load_local_regional_eda().get("cities", {}).get(city_name)
        if not eda:
            return None
        gw = _load_eastern_groundwater() if city_name == "Dammam" else []
        return {
            "location_id": None,
            "city": city_name,
            "region": farm.region,
            "climate_summary": {"status": "ok", "source": "Open-Meteo 2016-2025", **eda},
            "water_reference": {
                "status": "reference_estimate" if gw else "insufficient_data",
                "parameters": gw,
            },
            "air_quality_summary": {
                "status": "ok",
                "pm10_mean_ug_m3": eda.get("pm10_mean_ug_m3"),
                "pm25_mean_ug_m3": eda.get("pm25_mean_ug_m3"),
                "dust_mean_ug_m3": eda.get("dust_mean_ug_m3"),
                "note": "Air does not have a conventional pH measurement.",
            },
            "data_mode": "research",
            "limitations": [
                "Outdoor regional climate is not a greenhouse measurement.",
                "Regional water chemistry is a published reference, not a farm reservoir measurement.",
            ],
        }

    climate_summary = _summarize_climate(loc.id)
    water_ref = _summarize_water(loc.id, farm.water_source_type)
    air_summary = _summarize_air(loc.id)

    return {
        "location_id": loc.id,
        "city": loc.city,
        "region": loc.region.name if loc.region else None,
        "coordinates": {"latitude": float(loc.latitude), "longitude": float(loc.longitude)},
        "climate_summary": climate_summary,
        "water_reference": water_ref,
        "air_quality_summary": air_summary,
        "data_mode": "research",
        "limitations": [
            "Outdoor regional climate is not a greenhouse measurement.",
            "Regional water chemistry is a published reference, not a farm reservoir measurement.",
        ],
    }


def _summarize_climate(location_id: str, start: Optional[str] = None, end: Optional[str] = None) -> dict:
    q = db.session.query(
        RegionalClimate.metric,
        func.count(RegionalClimate.id),
        func.min(RegionalClimate.value),
        func.avg(RegionalClimate.value),
        func.max(RegionalClimate.value),
        func.max(RegionalClimate.unit),
    ).filter(RegionalClimate.location_id == location_id)
    if start:
        q = q.filter(RegionalClimate.at >= datetime.fromisoformat(start))
    if end:
        q = q.filter(RegionalClimate.at <= datetime.fromisoformat(end))
    rows = q.group_by(RegionalClimate.metric).all()
    if not rows:
        return {"status": "insufficient_data", "metrics": {}}

    metrics = {}
    for metric, cnt, mn, avg, mx, unit in rows:
        metrics[metric] = {
            "count": int(cnt),
            "min": round(float(mn), 2) if mn is not None else None,
            "mean": round(float(avg), 2) if avg is not None else None,
            "max": round(float(mx), 2) if mx is not None else None,
            "unit": unit,
        }

    heat_days = (
        db.session.query(func.count(RegionalClimate.id))
        .filter(
            RegionalClimate.location_id == location_id,
            RegionalClimate.metric == "temperature_2m_max",
            RegionalClimate.value >= 40.0,
        )
        .scalar()
        or 0
    )

    return {
        "status": "ok",
        "metrics": metrics,
        "extreme_heat_days_gte_40c": int(heat_days),
    }


def _summarize_water(location_id: str, source_type: Optional[str] = None) -> dict:
    q = db.session.query(WaterSourceProfile).filter(WaterSourceProfile.location_id == location_id)
    if source_type and source_type != "unknown":
        q = q.filter(WaterSourceProfile.source_type == source_type)
    rows = q.all()
    if not rows:
        return {
            "status": "insufficient_data",
            "parameters": [],
            "note": "No published regional water chemistry sample found for this location/source.",
        }
    return {
        "status": "reference_estimate",
        "parameters": [
            {
                "source_type": r.source_type,
                "parameter": r.parameter,
                "value": float(r.value) if r.value is not None else None,
                "min_value": float(r.min_value) if r.min_value is not None else None,
                "max_value": float(r.max_value) if r.max_value is not None else None,
                "unit": r.unit,
                "basis": r.basis,
                "sample_count": r.sample_count,
            }
            for r in rows
        ],
    }


def _summarize_air(location_id: str) -> dict:
    rows = (
        db.session.query(
            RegionalAirQuality.metric,
            func.count(RegionalAirQuality.id),
            func.avg(RegionalAirQuality.value),
            func.max(RegionalAirQuality.value),
            func.max(RegionalAirQuality.unit),
        )
        .filter(RegionalAirQuality.location_id == location_id)
        .group_by(RegionalAirQuality.metric)
        .all()
    )
    if not rows:
        return {"status": "insufficient_data", "metrics": {}}
    return {
        "status": "ok",
        "metrics": {
            m: {
                "count": int(cnt),
                "mean": round(float(avg), 2) if avg is not None else None,
                "max": round(float(mx), 2) if mx is not None else None,
                "unit": unit,
            }
            for m, cnt, avg, mx, unit in rows
        },
        "note": "Air does not have a conventional pH measurement.",
    }


def get_regional_profile(
    region_id: str,
    location_id: Optional[str] = None,
    from_dt: str = "2016-01-01",
    to_dt: str = "2025-12-31",
) -> dict:
    region = db.session.query(Region).filter_by(id=region_id).first()
    if not region:
        return {"status": "unavailable", "message": "Region not found"}

    loc = None
    if location_id:
        loc = db.session.query(RegionalLocation).filter_by(id=location_id, region_id=region_id).first()
    elif region.locations:
        loc = region.locations[0]

    if not loc:
        return {"status": "insufficient_data", "region": region.name}

    return {
        "status": "ok",
        "region": {"id": region.id, "name": region.name, "name_ar": region.name_ar},
        "location": {
            "id": loc.id,
            "city": loc.city,
            "latitude": float(loc.latitude),
            "longitude": float(loc.longitude),
        },
        "period": {"from": from_dt, "to": to_dt},
        "climate": _summarize_climate(loc.id, from_dt, to_dt),
        "water_dna": _summarize_water(loc.id),
        "air_quality": _summarize_air(loc.id),
        "data_mode": "research",
        "limitations": [
            "Outdoor regional climate and reanalysis data are not greenhouse measurements.",
            "Regional water chemistry is a reference, not an individual farm measurement.",
        ],
    }


def get_atlas_layer(layer: str = "climate", period: Optional[str] = None) -> dict:
    """Return GeoJSON FeatureCollection for the Saudi Farm Opportunity Atlas."""
    locations = db.session.query(RegionalLocation).all()
    features = []

    for loc in locations:
        props = {
            "location_id": loc.id,
            "city": loc.city,
            "city_ar": loc.city_ar,
            "region": loc.region.name if loc.region else None,
            "layer": layer,
            "status": "insufficient_data",
            "value": None,
            "unit": None,
        }

        if layer in ("climate", "heat"):
            clim = _summarize_climate(loc.id)
            tmax = clim.get("metrics", {}).get("temperature_2m_max")
            if tmax:
                props["value"] = tmax["mean"]
                props["max"] = tmax["max"]
                props["unit"] = tmax["unit"]
                props["heat_days_gte_40c"] = clim.get("extreme_heat_days_gte_40c")
                props["status"] = "ok"
        elif layer == "water":
            water = _summarize_water(loc.id)
            if water["parameters"]:
                tds = next((p for p in water["parameters"] if p["parameter"] == "tds"), None)
                if tds:
                    props["value"] = tds["value"]
                    props["unit"] = tds["unit"]
                    props["status"] = "reference_estimate"
        elif layer in ("air", "dust"):
            air = _summarize_air(loc.id)
            pm10 = air.get("metrics", {}).get("pm10")
            if pm10:
                props["value"] = pm10["mean"]
                props["unit"] = pm10["unit"]
                props["status"] = "ok"

        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [float(loc.longitude), float(loc.latitude)],
            },
            "properties": props,
        })

    return {
        "type": "FeatureCollection",
        "layer": layer,
        "period": period,
        "features": features,
        "limitations": [
            "Null values indicate no verified regional data (render gray/hatched, never zero).",
            "Sparse water samples are not spatially interpolated across entire provinces.",
        ],
    }


def compare_regions(
    location_ids: list[str],
    period: Optional[str] = None,
    crop: Optional[str] = None,
    system: Optional[str] = None,
) -> dict:
    comparisons = []
    for lid in location_ids[:5]:
        loc = db.session.query(RegionalLocation).filter_by(id=lid).first()
        if not loc:
            continue
        comparisons.append({
            "location_id": loc.id,
            "city": loc.city,
            "region": loc.region.name if loc.region else None,
            "climate": _summarize_climate(loc.id),
            "water": _summarize_water(loc.id),
            "air_quality": _summarize_air(loc.id),
        })
    return {
        "status": "ok" if comparisons else "insufficient_data",
        "period": period,
        "crop": crop,
        "system": system,
        "locations": comparisons,
        "limitations": ["Comparison reflects outdoor regional conditions and published water references."],
    }


def replay_climate(location_id: Optional[str], year: Optional[int], month: Optional[int], crop: str = "lettuce") -> dict:
    """Climate Time Machine: replay actual historical weather for a location/year/month."""
    if not location_id:
        return {"status": "insufficient_data", "message": "location_id required"}

    loc = db.session.query(RegionalLocation).filter_by(id=location_id).first()
    if not loc:
        return {"status": "unavailable", "message": "Location not found"}

    q = db.session.query(RegionalClimate).filter(RegionalClimate.location_id == location_id)
    if year:
        q = q.filter(func.extract("year", RegionalClimate.at) == int(year))
    if month:
        q = q.filter(func.extract("month", RegionalClimate.at) == int(month))

    rows = q.order_by(RegionalClimate.at).limit(2000).all()
    if not rows:
        return {
            "status": "insufficient_data",
            "city": loc.city,
            "year": year,
            "month": month,
            "series": [],
        }

    series = [
        {
            "at": r.at.isoformat(),
            "metric": r.metric,
            "value": float(r.value) if r.value is not None else None,
            "unit": r.unit,
        }
        for r in rows
    ]
    return {
        "status": "ok",
        "city": loc.city,
        "year": year,
        "month": month,
        "crop": crop,
        "series": series,
        "data_mode": "research",
        "limitations": ["Actual historical outdoor conditions. Greenhouse indoor climate depends on cooling/insulation."],
    }


def simulate_relocation(body: dict) -> dict:
    """GeoTwin AI: virtual farm relocation comparison holding farm config constant."""
    farm_id = body.get("farm_id")
    candidate_loc_id = body.get("candidate_location_id")
    farm = db.session.query(Farm).filter_by(id=farm_id).first() if farm_id else None
    cand = db.session.query(RegionalLocation).filter_by(id=candidate_loc_id).first() if candidate_loc_id else None
    if not farm or not cand:
        return {"status": "insufficient_data", "message": "Valid farm_id and candidate_location_id required"}

    baseline = get_regional_context(farm)
    candidate_ctx = {
        "location_id": cand.id,
        "city": cand.city,
        "region": cand.region.name if cand.region else None,
        "climate_summary": _summarize_climate(cand.id),
        "water_reference": _summarize_water(cand.id, farm.water_source_type),
        "air_quality_summary": _summarize_air(cand.id),
    }

    return {
        "status": "reference_estimate",
        "farm_configuration": {
            "system_type": farm.system_type,
            "capacity_l": float(farm.capacity_l) if farm.capacity_l else None,
            "water_source_type": farm.water_source_type,
        },
        "baseline": baseline,
        "candidate": candidate_ctx,
        "limitations": [
            "Compares regional outdoor climate and published water references with identical farm assumptions.",
            "Does not claim validated regional yield differences without paired local farm data.",
        ],
    }


def match_crops_for_location(body: dict) -> dict:
    """CropMatch AI: transparent multi-criteria crop suitability scoring."""
    location_id = body.get("location_id")
    system_type = body.get("system_type", "hydroponics")

    profiles = db.session.query(CropProfile).all()
    crops_seen: dict[str, list[CropProfile]] = {}
    for p in profiles:
        crops_seen.setdefault(p.crop, []).append(p)

    climate = _summarize_climate(location_id) if location_id else {"status": "insufficient_data", "metrics": {}}
    water = _summarize_water(location_id) if location_id else {"status": "insufficient_data", "parameters": []}

    candidates = []
    for crop_name, params in crops_seen.items():
        score = 70.0  # Base reference score before regional penalties
        constraints = []
        if climate.get("extreme_heat_days_gte_40c", 0) > 30 and crop_name in ("lettuce", "spinach", "strawberry"):
            score -= 20.0
            constraints.append("High outdoor heat exposure (>40°C days); requires active greenhouse cooling.")
        if crop_name == "lettuce":
            ml_supported = True
        else:
            ml_supported = False

        candidates.append({
            "crop": crop_name,
            "suitability_score": round(max(0.0, min(100.0, score)), 1),
            "system_type": system_type,
            "ml_yield_model_supported": ml_supported,
            "constraints": constraints,
            "parameter_count": len(params),
        })

    candidates.sort(key=lambda x: x["suitability_score"], reverse=True)
    return {
        "status": "reference_estimate",
        "location_id": location_id,
        "candidates": candidates,
        "climate_context": climate,
        "water_context": water,
        "limitations": [
            "Suitability uses transparent multi-criteria rules and sourced crop profiles.",
            "Only lettuce has research-trained ML yield models; other crops use reference profiles only.",
        ],
    }
