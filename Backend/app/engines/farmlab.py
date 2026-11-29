"""
maḥṣūl — FarmLab What-If Simulation Engine
Compares baseline vs proposed scenario with explicit validity & limitations.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from app.database.connection import db
from app.database.models import CropCycle, Farm
from app.engines.aquagenome import compute_water_balance
from app.engines.growthsense import get_crop_targets
from app.engines.yieldsense import estimate_yield


def run_scenario(farm_id: str, cycle_id: Optional[str], body: dict) -> dict:
    farm = db.session.query(Farm).filter_by(id=farm_id).first()
    cycle = db.session.query(CropCycle).filter_by(id=cycle_id).first() if cycle_id else None

    crop = (body.get("crop") or (cycle.crop if cycle else "lettuce")).lower()
    system_type = body.get("system_type") or (farm.system_type if farm else "hydroponics")
    water_budget_l = body.get("water_budget_l")
    target_ec = body.get("target_ec_ms_cm")
    target_temp = body.get("target_water_temp_c")
    water_price = body.get("water_price_per_l") or (float(farm.water_price_per_l) if farm and farm.water_price_per_l is not None else None)
    plant_count = body.get("plant_count") or (cycle.plant_count if cycle else None)

    targets = get_crop_targets(crop, system_type)
    violations = []

    if target_ec is not None and "ec" in targets:
        ec_t = targets["ec"]
        if float(target_ec) < ec_t["min"] or float(target_ec) > ec_t["max"]:
            violations.append(f"Target EC {target_ec} mS/cm is outside {crop} target range [{ec_t['min']}, {ec_t['max']}].")

    if target_temp is not None and "water_temp" in targets:
        wt_t = targets["water_temp"]
        if float(target_temp) < wt_t["min"] or float(target_temp) > wt_t["max"]:
            violations.append(f"Target water temp {target_temp} °C is outside {crop} target range [{wt_t['min']}, {wt_t['max']}].")

    baseline_water = compute_water_balance(farm_id, cycle_id, datetime.now(timezone.utc))
    baseline_yield = estimate_yield(farm_id, cycle_id)

    max_budget_cost = (
        round(float(water_budget_l) * float(water_price), 2)
        if water_budget_l is not None and water_price is not None
        else None
    )

    return {
        "status": "illustrative_simulation" if baseline_yield.get("status") != "ok" else "reference_estimate",
        "scenario_validity": "constraint_violation" if violations else "feasible_reference",
        "crop": crop,
        "system_type": system_type,
        "plant_count": plant_count,
        "baseline": {
            "yield_kg": baseline_yield.get("projected_total_fresh_kg"),
            "water_l": baseline_water.get("freshwater_in_l"),
            "water_cost": baseline_water.get("water_cost"),
        },
        "candidate": {
            "water_budget_l": float(water_budget_l) if water_budget_l is not None else None,
            "target_ec_ms_cm": float(target_ec) if target_ec is not None else None,
            "target_water_temp_c": float(target_temp) if target_temp is not None else None,
            "water_price_per_l": float(water_price) if water_price is not None else None,
            "max_budget_cost": max_budget_cost,
            "currency": farm.currency if farm else "SAR",
        },
        "violations": violations,
        "model_version": baseline_yield.get("model_version"),
        "data_mode": "live",
        "assumptions": [
            "Water budget × price represents maximum budget cost, not guaranteed actual consumption.",
            "Cooling energy costs for lowering water temperature are excluded unless explicitly supplied.",
        ],
    }
