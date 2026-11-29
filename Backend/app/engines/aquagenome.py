"""
maḥṣūl — AquaGenome Water & Nutrient Accounting Engine
"""
from __future__ import annotations

from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Optional

import pandas as pd

from app.config import settings
from app.database.connection import db
from app.database.models import Farm, Harvest, Observation, ResourceEvent


@lru_cache(maxsize=1)
def get_d3_wue_benchmarks() -> Optional[dict]:
    """Load University of Bologna (D3) Water-Use Efficiency benchmarks from staged CSV."""
    d3_path = settings.data_path / "staged" / "d3_bologna_wue.csv"
    if not d3_path.exists():
        return None
    df = pd.read_csv(d3_path)
    wue_col = "WUE (g FW l-1 H2O)"
    rec_col = "WUE - H20 recovery (g FW l-1 H2O)"
    if wue_col not in df.columns:
        return None
    return {
        "source_id": "D3",
        "source": "University of Bologna Vertical Farms WUE Dataset (amsacta.unibo.it/id/eprint/8155/)",
        "sample_count": int(len(df)),
        "wue_g_fw_per_l": {
            "mean": round(float(df[wue_col].mean()), 2),
            "min": round(float(df[wue_col].min()), 2),
            "max": round(float(df[wue_col].max()), 2),
        },
        "wue_with_recovery_g_fw_per_l": {
            "mean": round(float(df[rec_col].mean()), 2),
            "min": round(float(df[rec_col].min()), 2),
            "max": round(float(df[rec_col].max()), 2),
        } if rec_col in df.columns else None,
    }


def compute_water_balance(farm_id: str, cycle_id: Optional[str], as_of: datetime) -> dict:
    """
    Compute water balance and nutrient ledger for the given boundary (cycle or farm).
    Never double-counts internally recirculated water.
    Uses null (not 0) when denominators are missing or zero.
    """
    farm = db.session.query(Farm).filter_by(id=farm_id).first()
    q = db.session.query(ResourceEvent).filter(
        ResourceEvent.farm_id == farm_id,
        ResourceEvent.occurred_at <= as_of,
    )
    if cycle_id:
        q = q.filter(ResourceEvent.cycle_id == cycle_id)
    events = q.all()

    freshwater_in = sum(float(e.volume_l or 0) for e in events if e.event_type == "water_added")
    discharged = sum(float(e.volume_l or 0) for e in events if e.event_type == "water_discharged")
    recovered = sum(float(e.volume_l or 0) for e in events if e.event_type == "water_recovered")
    nutrient_product_g = sum(float(e.mass_g or 0) for e in events if e.event_type == "nutrient_added" and not e.element)
    nutrient_element_g = sum(float(e.mass_g or 0) for e in events if e.event_type == "nutrient_added" and e.element)

    has_resource_data = bool(events)
    if not events:
        res_obs_q = db.session.query(Observation).filter(
            Observation.farm_id == farm_id,
            Observation.observed_at <= as_of,
            Observation.parameter.in_(["water_added", "water_discharged", "water_recovered", "nutrients_added"]),
        )
        if cycle_id:
            res_obs_q = res_obs_q.filter(Observation.cycle_id == cycle_id)
        res_obs = res_obs_q.all()
        if res_obs:
            has_resource_data = True
            freshwater_in = sum(float(o.value_num or 0) for o in res_obs if o.parameter == "water_added")
            discharged = sum(float(o.value_num or 0) for o in res_obs if o.parameter == "water_discharged")
            recovered = sum(float(o.value_num or 0) for o in res_obs if o.parameter == "water_recovered")
            nutrient_product_g = sum(float(o.value_num or 0) for o in res_obs if o.parameter == "nutrients_added")

    # Reservoir start/end from observations if available
    obs_q = db.session.query(Observation).filter(
        Observation.farm_id == farm_id,
        Observation.observed_at <= as_of,
        Observation.parameter.in_(["reservoir_volume_initial", "reservoir_volume_current"]),
    )
    if cycle_id:
        obs_q = obs_q.filter(Observation.cycle_id == cycle_id)
    vol_obs = obs_q.order_by(Observation.observed_at.asc()).all()

    start_l = next((float(o.value_num) for o in vol_obs if o.parameter == "reservoir_volume_initial" and o.value_num is not None), None)
    end_l = next((float(o.value_num) for o in reversed(vol_obs) if o.parameter == "reservoir_volume_current" and o.value_num is not None), None)

    unaccounted_loss_l = None
    if start_l is not None and end_l is not None:
        unaccounted_loss_l = round(start_l + freshwater_in - end_l - discharged, 2)

    # Harvests
    hq = db.session.query(Harvest).filter(Harvest.farm_id == farm_id)
    if cycle_id:
        hq = hq.filter(Harvest.cycle_id == cycle_id)
    harvests = hq.all()
    marketable_kg = sum(float(h.marketable_kg or 0) for h in harvests)

    water_l_per_kg = round(freshwater_in / marketable_kg, 2) if marketable_kg > 0 and freshwater_in > 0 else None
    kg_per_l = round(marketable_kg / freshwater_in, 4) if freshwater_in > 0 and marketable_kg > 0 else None
    price = float(farm.water_price_per_l) if farm and farm.water_price_per_l is not None else None
    water_cost = round(freshwater_in * price, 2) if price is not None else None

    return {
        "boundary": "cycle" if cycle_id else "farm",
        "status": "ok" if has_resource_data else "insufficient_data",
        "freshwater_in_l": round(freshwater_in, 2) if has_resource_data else None,
        "discharged_l": round(discharged, 2) if has_resource_data else None,
        "recovered_l": round(recovered, 2) if has_resource_data else None,
        "unaccounted_loss_l": unaccounted_loss_l,
        "marketable_kg": round(marketable_kg, 3) if harvests else None,
        "water_l_per_kg": water_l_per_kg,
        "kg_per_l": kg_per_l,
        "water_cost": water_cost,
        "currency": farm.currency if farm else "SAR",
        "nutrient_product_g": round(nutrient_product_g, 2) if nutrient_product_g > 0 else None,
        "nutrient_element_g": round(nutrient_element_g, 2) if nutrient_element_g > 0 else None,
        "research_benchmarks": get_d3_wue_benchmarks(),
        "limitations": [
            "Recirculated water is not counted as new freshwater withdrawal.",
            "Water intensity (L/kg) requires confirmed harvest mass > 0.",
        ],
    }
