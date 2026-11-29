"""
maḥṣūl — CropGuard AI Engine
Farm health scoring, descriptive trends, diagnostic hypotheses,
anomaly detection, early warnings, and dynamic recommendations.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

import numpy as np

from app.database.connection import db
from app.database.models import CropCycle, Farm, Observation, ResourceEvent
from app.engines.growthsense import get_crop_targets

HEALTH_WEIGHTS = {
    "ph": 20.0,
    "ec": 25.0,
    "water_temp": 20.0,
    "water_availability": 15.0,
    "circulation": 10.0,
    "light": 10.0,
}

STALE_HOURS = 48.0


def _latest_observations(farm_id: str, cycle_id: Optional[str], as_of: datetime) -> dict[str, Observation]:
    q = db.session.query(Observation).filter(
        Observation.farm_id == farm_id,
        Observation.observed_at <= as_of,
        Observation.quality_state != "stale",
    )
    if cycle_id:
        q = q.filter(Observation.cycle_id == cycle_id)
    rows = q.order_by(Observation.observed_at.desc()).limit(300).all()
    latest: dict[str, Observation] = {}
    for r in rows:
        if r.parameter not in latest:
            latest[r.parameter] = r
    return latest


def _normalized_distance(val: float, lo: Optional[float], hi: Optional[float]) -> float:
    if lo is not None and val < lo:
        span = max(abs(lo) * 0.25, 0.5)
        return min(1.0, (lo - val) / span)
    if hi is not None and val > hi:
        span = max(abs(hi) * 0.25, 0.5)
        return min(1.0, (val - hi) / span)
    return 0.0


def compute_health_score(farm_id: str, cycle_id: Optional[str], as_of: datetime) -> dict:
    """Transparent rule-based 0–100 farm health index (not probability of crop failure)."""
    farm = db.session.query(Farm).filter_by(id=farm_id).first()
    cycle = db.session.query(CropCycle).filter_by(id=cycle_id).first() if cycle_id else None
    crop = cycle.crop if cycle else "lettuce"
    stage = cycle.user_confirmed_stage if cycle else None
    system_type = farm.system_type if farm else "hydroponics"

    targets = get_crop_targets(crop, system_type, stage)
    latest = _latest_observations(farm_id, cycle_id, as_of)

    available_weight = 0.0
    weighted_risk = 0.0
    contributions = []
    missing = []
    stale = []
    alerts = []
    recommendations = []

    param_map = {
        "ph": "ph",
        "ec": "ec",
        "water_temp": "water_temp",
        "water_availability": "reservoir_volume_current",
        "circulation": "mist_status" if system_type == "aeroponics" else "pump_status",
        "light": "dli",
    }

    critical_override = False

    for health_key, weight in HEALTH_WEIGHTS.items():
        obs_param = param_map[health_key]
        obs = latest.get(obs_param)
        if not obs:
            missing.append(obs_param)
            continue

        age_hours = (as_of - obs.observed_at.replace(tzinfo=timezone.utc) if obs.observed_at.tzinfo is None else as_of - obs.observed_at).total_seconds() / 3600.0
        if age_hours > STALE_HOURS:
            stale.append(obs_param)

        risk = 0.0
        if health_key == "circulation":
            txt = (obs.value_text or "").lower()
            if "fail" in txt or "off" in txt or (obs.value_num is not None and float(obs.value_num) == 0):
                risk = 1.0
                critical_override = True
                alerts.append({
                    "severity": "critical",
                    "metric": obs_param,
                    "message": f"Reported {obs_param} failure/interruption — urgent inspection required.",
                })
                recommendations.append({
                    "action_code": "CHECK_PUMP_MIST",
                    "action_text": f"Inspect {obs_param.replace('_', ' ')} immediately.",
                    "urgency": "critical",
                    "rationale": "Circulation/misting failure rapidly stresses roots.",
                })
        elif health_key == "water_availability" and obs.value_num is not None:
            vol = float(obs.value_num)
            cap = float(farm.capacity_l) if farm and farm.capacity_l else None
            if cap and vol < 0.2 * cap:
                risk = min(1.0, (0.2 * cap - vol) / (0.2 * cap))
                alerts.append({
                    "severity": "high",
                    "metric": "reservoir_volume_current",
                    "message": f"Reservoir volume ({vol:.1f} L) is below 20% of capacity ({cap:.1f} L).",
                })
                recommendations.append({
                    "action_code": "TOP_UP_RESERVOIR",
                    "action_text": "Verify reservoir level and top up freshwater.",
                    "urgency": "high",
                    "rationale": "Low reservoir volume risks pump cavitation and salt concentration.",
                })
        elif obs.value_num is not None and obs_param in targets:
            t = targets[obs_param]
            val = float(obs.value_num)
            risk = _normalized_distance(val, t["min"], t["max"])
            if risk > 0:
                sev = "high" if risk >= 0.6 else "attention"
                alerts.append({
                    "severity": sev,
                    "metric": obs_param,
                    "message": f"{obs_param.upper()} is {val:.2f} {obs.unit or ''} (target {t['min']}–{t['max']} {t['unit'] or ''}).",
                })
                extra_note = ""
                if obs_param == "ec" and farm and farm.water_source_type == "groundwater" and t["max"] is not None and val > t["max"]:
                    extra_note = " Groundwater source may carry elevated baseline TDS; verify RO/blending ratio."
                elif obs_param == "water_temp" and system_type == "aeroponics" and t["max"] is not None and val > t["max"]:
                    extra_note = " In aeroponics, warm mist/reservoir increases root-zone hypoxia risk."
                recommendations.append({
                    "action_code": f"VERIFY_{obs_param.upper()}",
                    "action_text": f"Verify calibrated {obs_param} meter and adjust for {crop} ({stage or 'general'} stage, {system_type}).",
                    "urgency": sev,
                    "rationale": f"Measured {obs_param} ({val:.2f}) outside {crop} target range ({t['min']}–{t['max']}).{extra_note}",
                })

        available_weight += weight
        weighted_risk += weight * risk
        contributions.append({"metric": obs_param, "weight": weight, "risk": round(risk, 3)})

    coverage_pct = round(available_weight, 1)
    if available_weight == 0:
        return {
            "score": None,
            "status": "insufficient_data",
            "coverage_pct": 0.0,
            "coverage": {"weighted_health_pct": 0.0, "missing": missing, "stale": stale},
            "method": "rule_index_v1",
            "contributions": [],
            "alerts": alerts,
            "recommendations": recommendations,
            "limitations": ["No recent farm measurements available to compute health score."],
        }

    score = round(100.0 * (1.0 - weighted_risk / available_weight), 1)
    if critical_override:
        status = "critical"
    elif coverage_pct < 60.0:
        status = "provisional"
    elif score >= 80:
        status = "stable"
    elif score >= 60:
        status = "attention"
    else:
        status = "high"

    return {
        "score": score,
        "status": status,
        "coverage_pct": coverage_pct,
        "coverage": {"weighted_health_pct": coverage_pct, "missing": missing, "stale": stale},
        "method": "rule_index_v1",
        "contributions": contributions,
        "alerts": alerts,
        "recommendations": recommendations,
        "limitations": [
            "Rule-based 0–100 index, not a probability of crop failure.",
            "Low-coverage scores (<60%) are marked provisional.",
        ],
    }


def run_descriptive_and_diagnostic(farm_id: str, cycle_id: Optional[str], as_of: datetime) -> dict:
    """Descriptive trends, diagnostic hypotheses, and baseline drift forecasts."""
    q = db.session.query(Observation).filter(
        Observation.farm_id == farm_id,
        Observation.observed_at <= as_of,
    )
    if cycle_id:
        q = q.filter(Observation.cycle_id == cycle_id)
    rows = q.order_by(Observation.observed_at.asc()).limit(1000).all()

    by_param: dict[str, list[Observation]] = {}
    for r in rows:
        if r.value_num is not None:
            by_param.setdefault(r.parameter, []).append(r)

    latest_metrics = []
    descriptive_series = {}
    forecasts = []

    for param, obs_list in by_param.items():
        vals = [float(o.value_num) for o in obs_list]
        last = obs_list[-1]
        latest_metrics.append({
            "key": param,
            "value": float(last.value_num),
            "unit": last.unit,
            "source_type": last.source_type,
            "quality": last.quality_state,
            "observed_at": last.observed_at.isoformat(),
        })
        descriptive_series[param] = {
            "count": len(vals),
            "mean": round(float(np.mean(vals)), 3),
            "std": round(float(np.std(vals)), 3) if len(vals) > 1 else 0.0,
            "min": round(float(np.min(vals)), 3),
            "max": round(float(np.max(vals)), 3),
            "unit": last.unit,
        }

        # Simple linear drift forecast for 1-3 days if >= 3 points
        if param in ("ph", "ec", "water_temp") and len(vals) >= 3:
            recent = vals[-7:]
            slope = float(np.polyfit(range(len(recent)), recent, 1)[0])
            pts = []
            for d in range(1, 4):
                pts.append({
                    "at": (as_of + timedelta(days=d)).isoformat(),
                    "value": round(vals[-1] + slope * d, 3),
                    "kind": "forecast",
                })
            forecasts.append({
                "metric": param,
                "unit": last.unit,
                "method": "linear_drift_baseline",
                "status": "provisional",
                "points": pts,
            })

    # Diagnostic rule engine
    diagnostic = []
    ec_list = by_param.get("ec", [])
    vol_list = by_param.get("reservoir_volume_current", [])
    if len(ec_list) >= 2 and float(ec_list[-1].value_num) > float(ec_list[-2].value_num) + 0.2:
        evidence = [f"EC rose from {float(ec_list[-2].value_num):.2f} to {float(ec_list[-1].value_num):.2f} mS/cm"]
        if len(vol_list) >= 2 and float(vol_list[-1].value_num) < float(vol_list[-2].value_num):
            evidence.append("Reservoir volume decreased over the same window")
        diagnostic.append({
            "hypothesis": "Possible salt/nutrient concentration due to water loss or evaporation",
            "evidence": evidence,
            "alternatives": ["Recent unlogged nutrient addition", "Sensor calibration drift"],
            "missing_checks": ["Verify reservoir volume and EC meter calibration"],
        })

    return {
        "latest_metrics": latest_metrics,
        "descriptive": {"summary_by_metric": descriptive_series},
        "diagnostic": diagnostic,
        "forecasts": forecasts,
    }
