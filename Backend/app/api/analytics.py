"""
maḥṣūl — Analytics & Alerts API
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask import Blueprint, g, jsonify, request

from app.core.firebase_auth import require_auth, require_farm_access
from app.database.connection import db
from app.database.models import Alert, AnalysisRun, Farm, Recommendation
from app.engines.aquagenome import compute_water_balance
from app.engines.cropguard import compute_health_score, run_descriptive_and_diagnostic
from app.engines.geosense import get_regional_context
from app.engines.yieldsense import estimate_yield
from app.services.auth_service import check_farm_access

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.post("/analytics/run")
@require_auth
@require_farm_access
def run_analytics():
    body = request.get_json(silent=True) or {}
    farm_id = body.get("farm_id")
    cycle_id = body.get("cycle_id")
    as_of_str = body.get("as_of")

    as_of = datetime.now(timezone.utc)
    if as_of_str:
        try:
            as_of = datetime.fromisoformat(str(as_of_str).replace("Z", "+00:00"))
        except ValueError:
            pass

    farm = db.session.query(Farm).filter_by(id=farm_id, is_active=True).first()
    if not farm:
        return jsonify({"error": {"code": "not_found", "message": "Farm not found"}, "meta": {}}), 404

    health = compute_health_score(farm_id, cycle_id, as_of)
    desc_diag = run_descriptive_and_diagnostic(farm_id, cycle_id, as_of)
    water_balance = compute_water_balance(farm_id, cycle_id, as_of)
    yield_est = estimate_yield(farm_id, cycle_id)
    regional = get_regional_context(farm)

    results = {
        "analysis_id": str(uuid.uuid4()),
        "farm_id": farm_id,
        "cycle_id": cycle_id,
        "as_of": as_of.isoformat(),
        "data_mode": "live",
        "coverage": health.get("coverage", {}),
        "metrics": desc_diag.get("latest_metrics", []),
        "health": health,
        "descriptive": desc_diag.get("descriptive", {}),
        "diagnostic": desc_diag.get("diagnostic", []),
        "forecasts": desc_diag.get("forecasts", []),
        "resources": water_balance,
        "yield": yield_est,
        "regional_context": regional,
        "alerts": health.get("alerts", []),
        "recommendations": health.get("recommendations", []),
        "limitations": [
            "Health score is a rule-based index, not a probability of crop failure.",
            "Regional climate and water profiles are contextual references, not farm measurements.",
        ],
    }

    run = AnalysisRun(
        farm_id=farm_id,
        cycle_id=cycle_id,
        as_of=as_of,
        results_json=results,
        status=health.get("status", "ok") if health.get("status") in (
            "ok", "provisional", "insufficient_data", "out_of_domain",
            "reference_estimate", "illustrative_simulation", "unavailable"
        ) else "ok",
        data_mode="live",
    )
    db.session.add(run)
    try:
        db.session.flush()
        for a in health.get("alerts", []):
            sev = a.get("severity", "attention")
            if sev not in ("stable", "attention", "high", "critical", "unknown"):
                sev = "attention"
            db.session.add(Alert(
                farm_id=farm_id,
                cycle_id=cycle_id,
                analysis_id=run.id,
                severity=sev,
                metric=a.get("metric", "unknown"),
                evidence_json={"message": a.get("message")},
                status="active",
            ))
        for rec in health.get("recommendations", []):
            db.session.add(Recommendation(
                farm_id=farm_id,
                cycle_id=cycle_id,
                analysis_id=run.id,
                action_code=rec.get("action_code", "REVIEW_FARM"),
                action_text=rec.get("action_text", ""),
                rationale=rec.get("rationale"),
                urgency=rec.get("urgency", "normal"),
                status="active",
            ))
        db.session.commit()
        results["analysis_id"] = run.id
    except Exception:
        db.session.rollback()

    return jsonify({"data": results, "meta": {"request_id": str(uuid.uuid4())}})


@analytics_bp.get("/analytics/latest")
@require_auth
@require_farm_access
def get_latest_analytics():
    farm_id = request.args.get("farm_id")
    cycle_id = request.args.get("cycle_id")

    q = db.session.query(AnalysisRun).filter_by(farm_id=farm_id)
    if cycle_id:
        q = q.filter(AnalysisRun.cycle_id == cycle_id)
    run = q.order_by(AnalysisRun.created_at.desc()).first()

    if not run:
        return jsonify({
            "data": {"status": "insufficient_data", "message": "No analytics run yet for this farm."},
            "meta": {"request_id": str(uuid.uuid4())},
        }), 200

    return jsonify({"data": run.results_json, "meta": {"request_id": str(uuid.uuid4())}})


@analytics_bp.get("/analytics/<analysis_id>")
@require_auth
def get_analysis(analysis_id: str):
    run = db.session.query(AnalysisRun).filter_by(id=analysis_id).first()
    if not run:
        return jsonify({"error": {"code": "not_found", "message": "Analysis not found"}, "meta": {}}), 404
    if g.user.role != "administrator" and not check_farm_access(g.user.id, run.farm_id):
        return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403
    return jsonify({"data": run.results_json, "meta": {"request_id": str(uuid.uuid4())}})


@analytics_bp.get("/alerts")
@require_auth
@require_farm_access
def list_alerts():
    farm_id = request.args.get("farm_id")
    cycle_id = request.args.get("cycle_id")
    q = db.session.query(Alert).filter_by(farm_id=farm_id)
    if cycle_id:
        q = q.filter(Alert.cycle_id == cycle_id)
    alerts = q.order_by(Alert.created_at.desc()).limit(100).all()
    return jsonify({
        "data": [{
            "id": a.id,
            "farm_id": a.farm_id,
            "cycle_id": a.cycle_id,
            "severity": a.severity,
            "metric": a.metric,
            "evidence_json": a.evidence_json,
            "status": a.status,
            "acknowledged_at": a.acknowledged_at.isoformat() if a.acknowledged_at else None,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        } for a in alerts],
        "meta": {"request_id": str(uuid.uuid4())},
    })


@analytics_bp.patch("/alerts/<alert_id>")
@require_auth
def acknowledge_alert(alert_id: str):
    alert = db.session.query(Alert).filter_by(id=alert_id).first()
    if not alert:
        return jsonify({"error": {"code": "not_found", "message": "Alert not found"}, "meta": {}}), 404
    if g.user.role != "administrator" and not check_farm_access(g.user.id, alert.farm_id):
        return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403
    body = request.get_json(silent=True) or {}
    alert.status = body.get("status", "acknowledged")
    if alert.status == "acknowledged":
        alert.acknowledged_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify({
        "data": {"id": alert.id, "status": alert.status},
        "meta": {"request_id": str(uuid.uuid4())},
    })
