"""
maḥṣūl — YieldSense AI Engine
Loads trained, evaluated ML artifacts when in-domain; abstains honestly otherwise.
Never mixes hydroponic and aeroponic models or applies lettuce models to other crops.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import joblib
import pandas as pd

from app.config import settings
from app.database.connection import db
from app.database.models import CropCycle, Farm, GrowthMeasurement, Observation

logger = logging.getLogger(__name__)


def _load_d7_aeroponic_reference() -> Optional[dict]:
    """Load D7 (Mendonca et al. 2025) aeroponic chamber microclimate reference."""
    d7_path = settings.data_path / "staged" / "d7_aeroponic_microclimate.csv"
    if not d7_path.exists():
        return None
    df = pd.read_csv(d7_path)
    return {
        "source_id": "D7",
        "doi": "10.5281/zenodo.21300353",
        "chambers": int(df["Chamber"].nunique()) if "Chamber" in df.columns else None,
        "rows": int(len(df)),
        "mean_air_temp_c": round(float(df["Mean_air_temperature_C"].mean()), 2),
        "mean_rh_pct": round(float(df["Mean_relative_humidity_pct"].mean()), 2),
        "mean_vpd_kpa": round(float(df["Vapour_pressure_deficit_kPa"].mean()), 3),
        "note": "D7 provides aeroponic chamber microclimate & ANOVA summaries only, not plant-level yield targets for ML training.",
    }


def _load_manifest(model_name: str) -> Optional[dict]:
    manifest_path = settings.model_path / f"{model_name}_manifest.json"
    if not manifest_path.exists():
        return None
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as exc:
        logger.warning("Failed to read manifest %s: %s", manifest_path, exc)
        return None


def estimate_yield(farm_id: str, cycle_id: Optional[str] = None) -> dict:
    """
    Estimate current/expected biomass for an active crop cycle.
    Distinguishes fresh biomass (g/plant or g/spot) from marketable harvest (kg).
    Abstains with `insufficient_data` or `out_of_domain` when unsupported.
    """
    farm = db.session.query(Farm).filter_by(id=farm_id).first()
    cycle = db.session.query(CropCycle).filter_by(id=cycle_id).first() if cycle_id else None

    if not farm or not cycle:
        return {
            "status": "insufficient_data",
            "biomass_g_per_unit": None,
            "marketable_kg": None,
            "model_version": None,
            "limitations": ["Active farm and crop cycle required for yield estimation."],
        }

    crop = (cycle.crop or "").lower().strip()
    system_type = farm.system_type or "hydroponics"

    # Separate hydroponic vs aeroponic models
    if system_type == "aeroponics":
        model_key = "aeroponics_yield"
    else:
        model_key = "hydroponics_lettuce_biomass"

    manifest = _load_manifest(model_key)
    artifact_path = settings.model_path / f"{model_key}.joblib"

    if manifest is None or not artifact_path.exists():
        resp = {
            "status": "insufficient_data",
            "crop": crop,
            "system_type": system_type,
            "biomass_g_per_unit": None,
            "marketable_kg": None,
            "model_version": None,
            "limitations": [f"No trained ML model artifact found for {system_type} / {crop}."],
        }
        if system_type == "aeroponics":
            resp["aeroponic_environmental_reference"] = _load_d7_aeroponic_reference()
        return resp

    supported_crops = [c.lower() for c in manifest.get("supported_crops", [])]
    if crop not in supported_crops:
        return {
            "status": "out_of_domain",
            "crop": crop,
            "system_type": system_type,
            "biomass_g_per_unit": None,
            "marketable_kg": None,
            "model_version": manifest.get("version"),
            "limitations": [
                f"Model {model_key} is validated only for {supported_crops}, not '{crop}'.",
                "Refusing to apply an unrelated crop model.",
            ],
        }

    # Compute crop age
    ref_date = cycle.transplant_at or cycle.planted_at
    if not ref_date:
        return {
            "status": "insufficient_data",
            "model_version": manifest.get("version"),
            "limitations": ["Planting or transplant date is required to estimate biomass."],
        }
    if ref_date.tzinfo is None:
        ref_date = ref_date.replace(tzinfo=timezone.utc)
    crop_age_days = max(0.0, (datetime.now(timezone.utc) - ref_date).total_seconds() / 86400.0)

    # Gather latest observations + growth measurements for D4 morphological features
    obs_rows = (
        db.session.query(Observation)
        .filter_by(farm_id=farm_id, cycle_id=cycle.id)
        .order_by(Observation.observed_at.desc())
        .limit(100)
        .all()
    )
    latest_vals: dict[str, float] = {}
    latest_texts: dict[str, str] = {}
    for o in obs_rows:
        if o.parameter not in latest_vals and o.value_num is not None:
            latest_vals[o.parameter] = float(o.value_num)
        if o.parameter not in latest_texts and o.value_text is not None:
            latest_texts[o.parameter] = str(o.value_text)

    latest_growth = (
        db.session.query(GrowthMeasurement)
        .filter_by(cycle_id=cycle.id)
        .order_by(GrowthMeasurement.observed_at.desc())
        .first()
    )

    feature_names = manifest.get("features", [])
    domain = manifest.get("domain", {})

    # Check age domain
    age_bounds = domain.get("age_days")
    if age_bounds and (crop_age_days < age_bounds[0] or crop_age_days > age_bounds[1]):
        return {
            "status": "out_of_domain",
            "crop": crop,
            "crop_age_days": round(crop_age_days, 1),
            "model_version": manifest.get("version"),
            "limitations": [f"Crop age {crop_age_days:.1f} days is outside training domain {age_bounds}."],
        }

    row_dict = {
        "longest_leaf_mm": latest_vals.get("longest_leaf_mm"),
        "widest_leaf_mm": latest_vals.get("widest_leaf_mm"),
        "head_width_mm": latest_vals.get("head_width_mm"),
        "leaf_number": latest_vals.get("leaf_number") or latest_vals.get("leaf_count") or (
            float(latest_growth.leaf_count) if latest_growth and latest_growth.leaf_count is not None else None
        ),
        "treatment": latest_texts.get("treatment") or "control",
        "age_days": crop_age_days,
        "ec_ms_cm": latest_vals.get("ec"),
        "ph": latest_vals.get("ph"),
        "water_temp_c": latest_vals.get("water_temp"),
        "air_temp_c": latest_vals.get("air_temp"),
        "humidity_pct": latest_vals.get("humidity"),
        "crop": crop,
    }

    numeric_morph = [f for f in ("longest_leaf_mm", "widest_leaf_mm", "head_width_mm", "leaf_number") if f in feature_names]
    provided_morph = [f for f in numeric_morph if row_dict.get(f) is not None]
    imputed_morph = [f for f in numeric_morph if row_dict.get(f) is None]

    if numeric_morph and not provided_morph:
        return {
            "status": "insufficient_data",
            "crop": crop,
            "system_type": system_type,
            "crop_age_days": round(crop_age_days, 1),
            "biomass_g_per_unit": None,
            "marketable_kg": None,
            "model_id": model_key,
            "model_version": manifest.get("version"),
            "required_features": numeric_morph,
            "limitations": [
                "At least one morphological measurement (longest_leaf_mm, widest_leaf_mm, head_width_mm, or leaf_number/leaf_count) is required for D4 Ridge biomass prediction.",
            ],
        }

    X = pd.DataFrame([{k: row_dict.get(k) for k in feature_names}])

    try:
        model = joblib.load(artifact_path)
        pred_g = float(model.predict(X)[0])
        pred_g = max(0.0, pred_g)
    except Exception as exc:
        logger.error("Model inference failed: %s", exc)
        return {"status": "unavailable", "limitations": [str(exc)]}

    plant_count = cycle.plant_count
    total_kg = round((pred_g * plant_count) / 1000.0, 3) if plant_count else None
    unit_basis = "g/spot" if system_type == "aeroponics" else "g/plant"
    pred_status = "provisional" if imputed_morph else "ok"
    limitations = list(manifest.get("limitations", []))
    if imputed_morph:
        limitations.append(f"Missing morphological features imputed to training medians: {imputed_morph}")

    return {
        "status": pred_status,
        "crop": crop,
        "system_type": system_type,
        "crop_age_days": round(crop_age_days, 1),
        "biomass_value": round(pred_g, 2),
        "biomass_unit": unit_basis,
        "projected_total_fresh_kg": total_kg,
        "plant_count": plant_count,
        "provided_features": provided_morph,
        "imputed_features": imputed_morph,
        "model_id": model_key,
        "model_version": manifest.get("version"),
        "evaluation_metrics": manifest.get("metrics"),
        "limitations": limitations,
    }
