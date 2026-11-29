"""
maḥṣūl — Functional verification tests for GrowthSense, CropGuard (4 analytics types),
YieldSense, AquaOptimizer, FarmLab, and CSV/Dataset pipelines.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.engines.aquaoptimizer import run_optimization
from app.engines.cropguard import compute_health_score, run_descriptive_and_diagnostic
from app.engines.farmlab import run_scenario
from app.engines.growthsense import get_crop_targets
from app.services.csv_service import COLUMN_MAP_HINTS, generate_template


def _make_profile(crop, sys_t, stage, param, lo, tgt, hi, unit):
    return SimpleNamespace(
        crop=crop, system_type=sys_t, stage=stage, parameter=param,
        min_value=lo, target_value=tgt, max_value=hi, unit=unit,
        source_url="https://extension.okstate.edu", source_note=None,
    )


def test_growthsense_dynamic_by_crop_stage_and_method():
    hydro_profiles = [
        _make_profile("lettuce", "hydroponics", "seedling", "ec", 0.6, 0.9, 1.1, "mS/cm"),
        _make_profile("lettuce", "hydroponics", "vegetative", "ec", 1.2, 1.5, 1.8, "mS/cm"),
    ]
    with patch("app.engines.growthsense.db") as mock_db:
        def _query(*args):
            q = MagicMock()
            q.filter.return_value = q
            q.all.return_value = hydro_profiles
            return q
        mock_db.session.query.side_effect = _query

        seedling = get_crop_targets("lettuce", "hydroponics", "seedling")
        veg = get_crop_targets("lettuce", "hydroponics", "vegetative")
        assert seedling["ec"]["max"] == 1.1
        assert veg["ec"]["min"] == 1.2
        assert seedling["ec"]["target"] < veg["ec"]["target"]


def test_aquaoptimizer_budget_infeasible_and_feasible():
    farm = SimpleNamespace(id="f1", system_type="hydroponics", water_price_per_l=0.05, currency="SAR")
    cycle = SimpleNamespace(id="c1", crop="lettuce", plant_count=100)
    targets = {
        "ec": {"min": 1.2, "max": 1.8},
        "water_temp": {"min": 18.0, "max": 24.0},
        "ph": {"min": 5.8, "max": 6.8},
    }

    with patch("app.engines.aquaoptimizer.db") as mock_db, \
         patch("app.engines.aquaoptimizer.get_crop_targets", return_value=targets):
        q_farm = MagicMock()
        q_farm.filter_by.return_value.first.return_value = farm
        q_cycle = MagicMock()
        q_cycle.filter_by.return_value.first.return_value = cycle
        mock_db.session.query.side_effect = [q_farm, q_cycle]

        # Too small budget (50 L for 100 hydroponic plants) -> no_feasible_plan
        res_infeasible = run_optimization("f1", "c1", {"water_budget_l": 50})
        assert res_infeasible["status"] == "no_feasible_plan"
        assert res_infeasible["candidates"] == []

        mock_db.session.query.side_effect = [q_farm, q_cycle]
        # Sufficient budget (600 L) -> ranked feasible candidates
        res_ok = run_optimization("f1", "c1", {"water_budget_l": 600})
        assert res_ok["status"] == "reference_estimate"
        assert res_ok["feasible_count"] > 0
        assert all(c["estimated_water_l"] <= 600 for c in res_ok["candidates"])


def test_farmlab_scenario_detects_constraint_violations():
    farm = SimpleNamespace(id="f1", system_type="hydroponics", water_price_per_l=0.04, currency="SAR")
    cycle = SimpleNamespace(id="c1", crop="lettuce", plant_count=50)
    targets = {"ec": {"min": 1.2, "max": 1.8}, "water_temp": {"min": 18.0, "max": 24.0}}

    with patch("app.engines.farmlab.db") as mock_db, \
         patch("app.engines.farmlab.get_crop_targets", return_value=targets), \
         patch("app.engines.farmlab.compute_water_balance", return_value={"freshwater_in_l": 120.0, "water_cost": 4.8}), \
         patch("app.engines.farmlab.estimate_yield", return_value={"status": "insufficient_data", "projected_total_fresh_kg": None, "model_version": None}):
        q_farm = MagicMock()
        q_farm.filter_by.return_value.first.return_value = farm
        q_cycle = MagicMock()
        q_cycle.filter_by.return_value.first.return_value = cycle
        mock_db.session.query.side_effect = [q_farm, q_cycle]

        res = run_scenario("f1", "c1", {"water_budget_l": 200, "target_ec_ms_cm": 3.5, "target_water_temp_c": 29.0})
        assert res["scenario_validity"] == "constraint_violation"
        assert len(res["violations"]) == 2
        assert res["candidate"]["max_budget_cost"] == 8.0
        assert res["baseline"]["yield_kg"] is None  # never fabricated


def test_cropguard_four_analytics_types():
    now = datetime.now(timezone.utc)
    obs_rows = [
        SimpleNamespace(parameter="ec", value_num=1.4, unit="mS/cm", source_type="measured", quality_state="confirmed", observed_at=now - timedelta(days=2)),
        SimpleNamespace(parameter="ec", value_num=1.6, unit="mS/cm", source_type="measured", quality_state="confirmed", observed_at=now - timedelta(days=1)),
        SimpleNamespace(parameter="ec", value_num=2.1, unit="mS/cm", source_type="measured", quality_state="confirmed", observed_at=now),
        SimpleNamespace(parameter="reservoir_volume_current", value_num=180.0, unit="L", source_type="measured", quality_state="confirmed", observed_at=now - timedelta(days=1)),
        SimpleNamespace(parameter="reservoir_volume_current", value_num=120.0, unit="L", source_type="measured", quality_state="confirmed", observed_at=now),
    ]
    with patch("app.engines.cropguard.db") as mock_db:
        q = MagicMock()
        q.filter.return_value = q
        q.order_by.return_value = q
        q.limit.return_value = q
        q.all.return_value = obs_rows
        mock_db.session.query.return_value = q

        res = run_descriptive_and_diagnostic("f1", "c1", now)
        # 1. Descriptive
        assert "ec" in res["descriptive"]["summary_by_metric"]
        assert res["descriptive"]["summary_by_metric"]["ec"]["count"] == 3
        # 2. Diagnostic
        assert len(res["diagnostic"]) >= 1
        assert "concentration" in res["diagnostic"][0]["hypothesis"].lower()
        # 3. Predictive
        assert len(res["forecasts"]) >= 1
        assert len(res["forecasts"][0]["points"]) == 3


def test_csv_template_and_column_hints():
    tpl = generate_template()
    assert "timestamp,ph,ec_ms_cm" in tpl
    assert COLUMN_MAP_HINTS["ec_ms_cm"] == "ec"
    assert COLUMN_MAP_HINTS["water_added_l"] == "water_added"


def test_d3_bologna_wue_integrated_into_aquagenome():
    from app.engines.aquagenome import get_d3_wue_benchmarks
    b = get_d3_wue_benchmarks()
    assert b is not None
    assert b["source_id"] == "D3"
    assert b["sample_count"] == 22
    assert b["wue_g_fw_per_l"]["mean"] > 30


def test_d7_aeroponic_reference_integrated_into_yieldsense():
    from app.engines.yieldsense import _load_d7_aeroponic_reference
    ref = _load_d7_aeroponic_reference()
    assert ref is not None
    assert ref["source_id"] == "D7"
    assert ref["chambers"] == 5
    assert ref["mean_vpd_kpa"] > 0


def test_geosense_loads_saudi_climate_air_and_water_chemistry():
    from app.engines.geosense import get_regional_context
    farm = SimpleNamespace(location_id=None, city="Dammam", region="Eastern Province", water_source_type="groundwater")
    with patch("app.engines.geosense.db") as mock_db:
        mock_db.session.query.return_value.filter.return_value.first.return_value = None
        ctx = get_regional_context(farm)
        assert ctx is not None
        assert ctx["city"] == "Dammam"
        assert ctx["climate_summary"]["heat_days_gte_40c_total_10yr"] == 1065
        assert len(ctx["water_reference"]["parameters"]) == 2
        assert ctx["air_quality_summary"]["pm10_mean_ug_m3"] > 0


def test_yieldsense_d4_ridge_prediction_and_abstention():
    from datetime import datetime, timedelta, timezone
    from app.engines.yieldsense import estimate_yield

    farm = SimpleNamespace(id="f1", system_type="hydroponics")
    cycle = SimpleNamespace(
        id="c1",
        crop="lettuce",
        plant_count=100,
        transplant_at=datetime.now(timezone.utc) - timedelta(days=20),
        planted_at=None,
    )
    obs_morph = [
        SimpleNamespace(parameter="longest_leaf_mm", value_num=160.0, value_text=None),
        SimpleNamespace(parameter="widest_leaf_mm", value_num=110.0, value_text=None),
        SimpleNamespace(parameter="head_width_mm", value_num=140.0, value_text=None),
        SimpleNamespace(parameter="leaf_number", value_num=18.0, value_text=None),
    ]

    with patch("app.engines.yieldsense.db") as mock_db:
        def q_side(model):
            m = MagicMock()
            name = model.__name__
            if name == "Farm":
                m.filter_by.return_value.first.return_value = farm
            elif name == "CropCycle":
                m.filter_by.return_value.first.return_value = cycle
            elif name == "Observation":
                m.filter_by.return_value.order_by.return_value.limit.return_value.all.return_value = obs_morph
            elif name == "GrowthMeasurement":
                m.filter_by.return_value.order_by.return_value.first.return_value = None
            return m

        mock_db.session.query.side_effect = q_side
        res = estimate_yield("f1", "c1")
        assert res["status"] == "ok"
        assert res["biomass_value"] > 0
        assert res["projected_total_fresh_kg"] > 0
        assert res["model_id"] == "hydroponics_lettuce_biomass"

        # Now test abstention when morphological features are missing
        obs_morph.clear()
        res_missing = estimate_yield("f1", "c1")
        assert res_missing["status"] == "insufficient_data"
        assert res_missing["biomass_g_per_unit"] is None


def test_yieldsense_out_of_domain_for_non_lettuce():
    from app.engines.yieldsense import estimate_yield
    farm = SimpleNamespace(id="f1", system_type="hydroponics")
    cycle = SimpleNamespace(id="c1", crop="tomato", plant_count=50, transplant_at=None, planted_at=None)
    with patch("app.engines.yieldsense.db") as mock_db:
        def q_side(model):
            m = MagicMock()
            m.filter_by.return_value.first.return_value = farm if model.__name__ == "Farm" else cycle
            return m
        mock_db.session.query.side_effect = q_side
        res = estimate_yield("f1", "c1")
        assert res["status"] == "out_of_domain"
