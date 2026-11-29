"""
maḥṣūl — AquaOptimizer Constrained Resource Optimization Engine
Uses bounded grid search over sourced crop target bands.
"""
from __future__ import annotations

from typing import Optional

from app.database.connection import db
from app.database.models import CropCycle, Farm
from app.engines.aquagenome import get_d3_wue_benchmarks
from app.engines.growthsense import get_crop_targets


def run_optimization(farm_id: str, cycle_id: Optional[str], body: dict) -> dict:
    """
    Enumerate bounded operating candidates within sourced crop target bands,
    filter by water budget and crop constraints, and return ranked Pareto candidates.
    """
    farm = db.session.query(Farm).filter_by(id=farm_id).first()
    cycle = db.session.query(CropCycle).filter_by(id=cycle_id).first() if cycle_id else None
    crop = (body.get("crop") or (cycle.crop if cycle else "lettuce")).lower()
    system_type = body.get("system_type") or (farm.system_type if farm else "hydroponics")
    stage = body.get("stage") or (getattr(cycle, "user_confirmed_stage", None) if cycle else None)

    targets = get_crop_targets(crop, system_type, stage)
    ec_band = targets.get("ec", {"min": 1.2, "max": 1.8})
    temp_band = targets.get("water_temp", {"min": 18.0, "max": 24.0})
    ph_band = targets.get("ph", {"min": 5.8, "max": 6.8})

    water_budget_l = body.get("water_budget_l")
    water_price = float(body.get("water_price_per_l") or (farm.water_price_per_l if farm and farm.water_price_per_l else 0.0))
    plant_count = int(body.get("plant_count") or (cycle.plant_count if cycle and cycle.plant_count else 100))

    # Minimum water demand heuristic per plant per cycle (transparently disclosed)
    min_water_per_plant_l = 3.5 if system_type == "hydroponics" else 1.5
    min_required_l = plant_count * min_water_per_plant_l

    if water_budget_l is not None and float(water_budget_l) < min_required_l:
        return {
            "status": "no_feasible_plan",
            "reason": f"Water budget ({water_budget_l} L) is below minimum estimated demand ({min_required_l:.1f} L) for {plant_count} plants.",
            "candidates": [],
            "assumptions": [f"Minimum demand estimate: {min_water_per_plant_l} L/plant for {system_type}."],
        }

    ec_vals = [round(ec_band["min"] + i * (ec_band["max"] - ec_band["min"]) / 4.0, 2) for i in range(5)]
    temp_vals = [round(temp_band["min"] + i * (temp_band["max"] - temp_band["min"]) / 4.0, 1) for i in range(5)]
    ph_mid = round((ph_band["min"] + ph_band["max"]) / 2.0, 2)

    candidates = []
    for ec in ec_vals:
        for wt in temp_vals:
            # Estimate relative transpiration/evaporation factor with water temp
            temp_factor = 1.0 + max(0.0, (wt - 20.0) * 0.02)
            est_water_l = round(min_required_l * temp_factor, 1)
            if water_budget_l is not None and est_water_l > float(water_budget_l):
                continue

            # Distance from band centers (lower = lower stress)
            ec_mid = (ec_band["min"] + ec_band["max"]) / 2.0
            temp_mid = (temp_band["min"] + temp_band["max"]) / 2.0
            stress_penalty = abs(ec - ec_mid) + 0.1 * abs(wt - temp_mid)

            candidates.append({
                "target_ec_ms_cm": ec,
                "target_water_temp_c": wt,
                "target_ph": ph_mid,
                "estimated_water_l": est_water_l,
                "estimated_water_cost": round(est_water_l * water_price, 2) if water_price else None,
                "currency": farm.currency if farm else "SAR",
                "stress_penalty": round(stress_penalty, 3),
            })

    candidates.sort(key=lambda c: (c["stress_penalty"], c["estimated_water_l"]))

    return {
        "status": "reference_estimate",
        "crop": crop,
        "stage": stage or "general",
        "system_type": system_type,
        "plant_count": plant_count,
        "feasible_count": len(candidates),
        "candidates": candidates[:10],
        "research_benchmarks": get_d3_wue_benchmarks(),
        "assumptions": [
            f"Target bands sourced from crop_profiles for {crop} ({system_type}, stage={stage or 'general'}).",
            f"Baseline water demand estimate: {min_water_per_plant_l} L/plant.",
        ],
        "limitations": [
            "Optimization respects sourced agronomic bounds; cooling energy costs are excluded unless provided.",
        ],
    }
