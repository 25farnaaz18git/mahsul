"""
maḥṣūl — Scenario simulation (FarmLab) and constrained optimization (AquaOptimizer) API
"""
from __future__ import annotations

import uuid

from flask import Blueprint, jsonify, request

from app.core.firebase_auth import require_auth, require_farm_access
from app.database.connection import db
from app.database.models import OptimizationRun, ScenarioRun
from app.engines.aquaoptimizer import run_optimization
from app.engines.farmlab import run_scenario

scenarios_bp = Blueprint("scenarios", __name__)


@scenarios_bp.post("/scenarios/run")
@require_auth
@require_farm_access
def run_scenario_endpoint():
    body = request.get_json(silent=True) or {}
    farm_id = body.get("farm_id")
    cycle_id = body.get("cycle_id")

    result = run_scenario(farm_id, cycle_id, body)
    run = ScenarioRun(
        farm_id=farm_id,
        cycle_id=cycle_id,
        inputs_json=body,
        results_json=result,
        model_version=result.get("model_version"),
        data_mode="live",
    )
    db.session.add(run)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()

    return jsonify({"data": result, "meta": {"request_id": str(uuid.uuid4())}})


@scenarios_bp.post("/scenarios/optimize")
@require_auth
@require_farm_access
def optimize_endpoint():
    body = request.get_json(silent=True) or {}
    farm_id = body.get("farm_id")
    cycle_id = body.get("cycle_id")

    result = run_optimization(farm_id, cycle_id, body)
    run = OptimizationRun(
        farm_id=farm_id,
        cycle_id=cycle_id,
        inputs_json=body,
        results_json=result,
        feasible_count=len(result.get("candidates", [])),
        data_mode="live",
    )
    db.session.add(run)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()

    return jsonify({"data": result, "meta": {"request_id": str(uuid.uuid4())}})
