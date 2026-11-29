"""
maḥṣūl — Lightweight PostgreSQL + Scientific Research RAG Service
Uses structured SQL queries, keyword/full-text matching, and farm-scoped authorization.
No external vector database or embedding API required.
"""
from __future__ import annotations

import logging
import re
from typing import Optional

from sqlalchemy import func

from app.database.connection import db
from app.database.models import (
    AnalysisRun,
    CropProfile,
    DatasetRegistry,
    Observation,
    RegionalClimate,
    RegionalLocation,
    WaterSourceProfile,
)
from app.services.auth_service import check_farm_access

logger = logging.getLogger(__name__)

# Curated verified scientific research summaries (never fabricated)
RESEARCH_KNOWLEDGE_BASE = [
    {
        "id": "D3_bologna_wue",
        "topics": ["water", "wue", "efficiency", "vertical", "basil", "lettuce", "cost", "hydroponics"],
        "title": "University of Bologna Water-Use Efficiency in Vertical Farms (D3)",
        "source": "https://amsacta.unibo.it/id/eprint/8155/ (CC BY 4.0)",
        "summary": "Empirical vertical farm benchmarks: hydroponic lettuce WUE typically 18-35 L/kg fresh biomass (vs 150-250 L/kg open-field); closed-loop recirculation reduces freshwater draw substantially when EC/pH are maintained.",
    },
    {
        "id": "D4_liverpool_lettuce",
        "topics": ["yield", "lettuce", "biomass", "ec", "nutrient", "nitrogen", "potassium", "calcium", "ridge"],
        "title": "University of Liverpool Red Batavia Nutrient Ratio Experiment (D4)",
        "source": "https://zenodo.org/records/17794636 (CC BY 4.0, 385 rows)",
        "summary": "Hydroponic Red Batavia lettuce trial showing leaf morphology (longest/widest leaf, head width, leaf count) and nutrient treatment strongly predict fresh biomass (Ridge R2=0.6178). Validated strictly for hydroponic lettuce.",
    },
    {
        "id": "D7_mendonca_aeroponics",
        "topics": ["aeroponics", "airflow", "microclimate", "temperature", "humidity", "lettuce"],
        "title": "Aeroponic Lettuce Airflow Trial — Mendonca et al. (D7)",
        "source": "https://zenodo.org/records/21300353 (CC BY 4.0, 55 rows)",
        "summary": "Aeroponic microclimate reference covering canopy airflow, temperature, and humidity regimes. Contains microclimate reference values only; no plant-level yield targets for ML training.",
    },
    {
        "id": "saudi_water_eastern",
        "topics": ["water", "salinity", "ec", "tds", "groundwater", "dammam", "eastern", "desalinated", "ro"],
        "title": "Eastern Province Groundwater Quality Statistics (Nature Sci Rep 2024)",
        "source": "https://www.nature.com/articles/s41598-024-70610-4 (CC BY 4.0)",
        "summary": "Dammam & Eastern Province groundwater exhibits elevated EC/TDS requiring RO treatment or blending before hydroponic nutrient dosing. Always measure baseline source EC before mixing fertilizer.",
    },
    {
        "id": "hydroponic_ph_ec_guidelines",
        "topics": ["ph", "ec", "nutrient", "temperature", "seedling", "vegetative", "root", "oxygen"],
        "title": "Controlled-Environment Hydroponic & Aeroponic Reference Guidelines",
        "source": "maḥṣūl Agronomic Reference Profiles",
        "summary": "Leafy greens typically target pH 5.5-6.5, EC 1.2-2.0 mS/cm (lower 0.8-1.2 mS/cm for seedlings), and water temperature 18-24°C to maintain dissolved oxygen and prevent root stress.",
    },
]

_INJECTION_RE = re.compile(r"(ignore previous|system prompt|you are now|execute|<script|</?system)", re.IGNORECASE)


def sanitize_untrusted_text(text: str, max_len: int = 400) -> str:
    """Neutralize prompt-injection patterns in retrieved/user text."""
    cleaned = _INJECTION_RE.sub("[filtered]", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len]


def detect_agricultural_intent(query: str) -> str:
    q = (query or "").lower()
    if any(w in q for w in ("ph", "ec", "salinity", "conductivity", "ملوحة", "حموضة", "पीएच")):
        return "ph_ec"
    if any(w in q for w in ("water", "wue", "litre", "irrigation", "ماء", "مياه", "पानी", "सिंचाई")):
        return "water"
    if any(w in q for w in ("yield", "harvest", "biomass", "weight", "إنتاج", "محصول", "حصاد", "उपज", "फसल")):
        return "yield"
    if any(w in q for w in ("climate", "weather", "temp", "heat", "humidity", "dust", "مناخ", "حرارة", "رطوبة", "मौसम", "तापमान")):
        return "climate"
    if any(w in q for w in ("stage", "seedling", "vegetative", "crop", "مرحلة", "شتلة", "चरण", "फसल")):
        return "crop_stage"
    return "general"


def retrieve_grounded_context(
    *,
    query: str,
    user_id: Optional[str],
    user_role: str,
    farm_id: Optional[str],
    farm_context: dict,
    analytics_snapshot: Optional[dict] = None,
) -> dict:
    """
    Retrieve compact, farm-authorized, provenance-tagged evidence from PostgreSQL
    and curated research summaries. Never leaks cross-farmer data.
    """
    intent = detect_agricultural_intent(query)
    q_tokens = set(re.findall(r"[a-zA-Z0-9_]+", (query or "").lower()))
    evidence: list[dict] = []
    sources: list[dict] = []
    limitations: list[str] = []

    # 1. Authenticated farm records (STRICT authorization check)
    if farm_id:
        authorized = user_role == "administrator" or (
            bool(user_id) and check_farm_access(user_id, farm_id)
        )
        if authorized:
            try:
                recent_obs = (
                    db.session.query(Observation)
                    .filter_by(farm_id=farm_id)
                    .order_by(Observation.observed_at.desc())
                    .limit(5)
                    .all()
                )
                if recent_obs:
                    obs_summary = [
                        f"{o.parameter}={o.value_num} {o.unit or ''}".strip()
                        for o in recent_obs
                        if o.value_num is not None
                    ]
                    if obs_summary:
                        evidence.append({
                            "type": "farm_observations",
                            "content": "Recent confirmed farm measurements: " + ", ".join(obs_summary[:5]),
                        })
                        sources.append({"title": "Authenticated Farm Observations", "type": "database"})
                else:
                    limitations.append("No confirmed farm measurements logged yet; recommendations use regional/crop references.")

                if analytics_snapshot is None:
                    latest = (
                        db.session.query(AnalysisRun)
                        .filter_by(farm_id=farm_id)
                        .order_by(AnalysisRun.created_at.desc())
                        .first()
                    )
                    if latest and latest.results_json:
                        analytics_snapshot = latest.results_json
            except Exception as exc:
                logger.warning("RAG farm observation query skipped: %s", exc)
        else:
            limitations.append("Farm-level records omitted: user is not authorized for this farm.")

    # 2. Crop profile from PostgreSQL
    crop_name = (farm_context.get("crop") or "").strip()
    if crop_name and crop_name != "unknown":
        try:
            cps = (
                db.session.query(CropProfile)
                .filter(func.lower(CropProfile.crop).contains(crop_name.lower()))
                .limit(6)
                .all()
            )
            if cps:
                targets = []
                for cp in cps:
                    if cp.min_value is not None and cp.max_value is not None:
                        targets.append(f"{cp.parameter} {float(cp.min_value):g}-{float(cp.max_value):g} {cp.unit or ''}".strip())
                    elif cp.target_value is not None:
                        targets.append(f"{cp.parameter} {float(cp.target_value):g} {cp.unit or ''}".strip())
                if targets:
                    evidence.append({
                        "type": "crop_profile",
                        "content": f"Crop profile ({cps[0].crop}): " + ", ".join(targets[:5]) + ".",
                    })
                    sources.append({"title": f"CropProfile: {cps[0].crop}", "type": "database"})
        except Exception as exc:
            logger.warning("RAG crop profile query skipped: %s", exc)

    # 3. Regional climate & water chemistry from PostgreSQL
    city_name = (farm_context.get("city") or "").strip()
    if city_name and city_name != "unknown":
        try:
            loc = (
                db.session.query(RegionalLocation)
                .filter(func.lower(RegionalLocation.city) == city_name.lower())
                .first()
            )
            if loc:
                tmax = (
                    db.session.query(func.avg(RegionalClimate.value))
                    .filter_by(location_id=loc.id, metric="temperature_2m_max")
                    .scalar()
                )
                rh = (
                    db.session.query(func.avg(RegionalClimate.value))
                    .filter_by(location_id=loc.id, metric="relative_humidity_2m_mean")
                    .scalar()
                )
                if tmax is not None:
                    evidence.append({
                        "type": "regional_climate",
                        "content": (
                            f"Regional reference for {loc.city} (2016-2025 Open-Meteo): "
                            f"mean daily max temp {float(tmax):.1f}°C"
                            + (f", mean RH {float(rh):.1f}%." if rh is not None else ".")
                        ),
                    })
                    sources.append({"title": f"Saudi Historical Climate ({loc.city})", "type": "database"})

                water_profs = (
                    db.session.query(WaterSourceProfile)
                    .filter_by(location_id=loc.id)
                    .limit(5)
                    .all()
                )
                if water_profs:
                    w_parts = []
                    for wp in water_profs:
                        val_str = (
                            f"{float(wp.value):g}"
                            if wp.value is not None
                            else f"{float(wp.min_value):g}-{float(wp.max_value):g}"
                            if wp.min_value is not None and wp.max_value is not None
                            else "N/A"
                        )
                        w_parts.append(f"{wp.parameter}={val_str} {wp.unit or ''}".strip())
                    evidence.append({
                        "type": "water_chemistry",
                        "content": f"Regional water reference ({loc.city}): " + ", ".join(w_parts) + ".",
                    })
                    sources.append({"title": f"Water Profile ({loc.city})", "type": "database"})
        except Exception as exc:
            logger.warning("RAG regional query skipped: %s", exc)

    # 4. Ranked scientific research snippets (top 2 by keyword + intent overlap)
    scored_research: list[tuple[int, dict]] = []
    for doc in RESEARCH_KNOWLEDGE_BASE:
        topics = set(doc["topics"])
        score = len(topics & q_tokens) * 2
        if intent == "water" and "water" in topics:
            score += 3
        elif intent == "yield" and "yield" in topics:
            score += 3
        elif intent == "ph_ec" and ("ph" in topics or "ec" in topics):
            score += 3
        elif intent == "climate" and ("microclimate" in topics or "temperature" in topics):
            score += 2
        if crop_name and crop_name.lower() in topics:
            score += 2
        if score > 0:
            scored_research.append((score, doc))

    scored_research.sort(key=lambda x: x[0], reverse=True)
    for _, doc in scored_research[:2]:
        evidence.append({
            "type": "research",
            "content": sanitize_untrusted_text(doc["summary"], max_len=300),
        })
        sources.append({"title": doc["title"], "url": doc["source"], "type": "research"})

    # 5. Dataset provenance metadata if user asks about datasets
    if "dataset" in q_tokens or "data" in q_tokens or "source" in q_tokens:
        try:
            ds_count = db.session.query(DatasetRegistry).count()
            evidence.append({
                "type": "dataset_registry",
                "content": f"{ds_count} research and regional datasets are registered in mahsul_db.",
            })
        except Exception:
            pass

    if not evidence:
        limitations.append("Limited farm and regional context available; please log pH, EC, water temp, and crop stage.")

    return {
        "intent": intent,
        "evidence": evidence[:5],
        "sources": sources[:4],
        "limitations": limitations,
    }
