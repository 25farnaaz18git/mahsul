"""
maḥṣūl — CSV import and dataset export service
"""
from __future__ import annotations
import hashlib, io, logging
from datetime import datetime, timezone
from typing import Optional
import pandas as pd
from werkzeug.datastructures import FileStorage
from app.database.connection import db
from app.database.models import CSVImportJob, CSVImportError, Observation
from app.services.storage_service import save_file, StorageError
from app.services.validation_service import validate_and_normalize_observation
from app.config import settings

logger = logging.getLogger(__name__)

TEMPLATE_COLUMNS = [
    "timestamp", "ph", "ec_ms_cm", "tds_mg_l", "water_temp_c", "air_temp_c",
    "humidity_pct", "water_added_l", "water_discharged_l", "reservoir_volume_l",
    "nutrients_added_g", "plant_height_cm", "biomass_g", "notes",
]

COLUMN_MAP_HINTS = {
    "timestamp": "observed_at", "time": "observed_at", "date": "observed_at",
    "ph": "ph", "ec": "ec", "ec_ms_cm": "ec", "ec_mscm": "ec",
    "tds": "tds", "tds_mg_l": "tds",
    "water_temp": "water_temp", "water_temp_c": "water_temp", "solution_temp": "water_temp",
    "air_temp": "air_temp", "air_temp_c": "air_temp", "temperature": "air_temp",
    "humidity": "humidity", "humidity_pct": "humidity", "rh": "humidity",
    "water_added": "water_added", "water_added_l": "water_added", "water_in": "water_added",
    "water_discharged": "water_discharged", "water_discharged_l": "water_discharged",
    "water_recovered": "water_recovered", "water_recovered_l": "water_recovered",
    "reservoir_volume": "reservoir_volume_current", "reservoir_volume_l": "reservoir_volume_current",
    "nutrients_added": "nutrients_added", "nutrients_added_g": "nutrients_added",
    "plant_height": "plant_height", "plant_height_cm": "plant_height",
    "biomass": "biomass", "biomass_g": "biomass",
    "fresh_weight": "biomass", "fw": "biomass",
    "dli": "dli", "dli_mol_m2_day": "dli", "daily_light_integral": "dli",
    "pump_status": "pump_status", "pump": "pump_status",
    "mist_status": "mist_status", "misting_status": "mist_status",
    "dissolved_oxygen": "dissolved_oxygen", "do": "dissolved_oxygen", "do_mg_l": "dissolved_oxygen",
    "n": "n", "nitrogen": "n", "n_mg_l": "n",
    "p": "p", "phosphorus": "p", "p_mg_l": "p",
    "k": "k", "potassium": "k", "k_mg_l": "k",
    "ca": "ca", "calcium": "ca", "ca_mg_l": "ca",
    "mg": "mg", "magnesium": "mg", "mg_mg_l": "mg",
    "s": "s", "sulfur": "s", "s_mg_l": "s",
    "longest_leaf_mm": "longest_leaf_mm", "widest_leaf_mm": "widest_leaf_mm",
    "head_width_mm": "head_width_mm", "leaf_number": "leaf_number",
}

PARAM_UNITS = {
    "ph": None, "ec": "mS/cm", "tds": "mg/L", "water_temp": "°C",
    "air_temp": "°C", "humidity": "%", "water_added": "L",
    "water_discharged": "L", "water_recovered": "L", "reservoir_volume_current": "L",
    "nutrients_added": "g", "plant_height": "cm", "biomass": "g",
    "dli": "mol/m²/d", "dissolved_oxygen": "mg/L",
    "n": "mg/L", "p": "mg/L", "k": "mg/L", "ca": "mg/L", "mg": "mg/L", "s": "mg/L",
    "longest_leaf_mm": "mm", "widest_leaf_mm": "mm", "head_width_mm": "mm", "leaf_number": "count",
}

RESOURCE_EVENT_PARAMS = {
    "water_added": "water_added",
    "water_discharged": "water_discharged",
    "water_recovered": "water_recovered",
    "nutrients_added": "nutrient_added",
}


def process_csv_upload(file: FileStorage, farm_id: str, user_id: str, cycle_id: Optional[str] = None) -> dict:
    content = file.read()
    file.seek(0)
    sha256 = hashlib.sha256(content).hexdigest()

    # Duplicate detection
    existing = db.session.query(CSVImportJob).filter_by(farm_id=farm_id, file_sha256=sha256).first()
    if existing:
        return {"job_id": existing.id, "status": "duplicate", "message": "This file was already imported."}

    if len(content) > settings.max_csv_upload_mb * 1024 * 1024:
        raise ValueError(f"CSV exceeds {settings.max_csv_upload_mb}MB limit")

    try:
        df = pd.read_csv(io.BytesIO(content), nrows=settings.max_csv_rows + 1)
    except Exception as exc:
        raise ValueError(f"Could not parse CSV: {exc}")

    if len(df) > settings.max_csv_rows:
        raise ValueError(f"CSV exceeds {settings.max_csv_rows} row limit")

    # Save file
    file.seek(0)
    try:
        saved = save_file(file, farm_id, "csv_upload", settings.max_csv_upload_mb)
    except StorageError as exc:
        raise ValueError(str(exc))

    # Auto-detect column mapping
    column_mapping = {}
    for col in df.columns:
        normalized = col.lower().strip().replace(" ", "_").replace("-", "_")
        if normalized in COLUMN_MAP_HINTS:
            column_mapping[col] = COLUMN_MAP_HINTS[normalized]

    # Validation summary
    missing_values = df.isnull().sum().to_dict()
    validation_summary = {
        "row_count": len(df),
        "column_count": len(df.columns),
        "columns": list(df.columns),
        "auto_mapped": column_mapping,
        "missing_values": {k: int(v) for k, v in missing_values.items()},
        "sample_rows": df.head(5).where(df.head(5).notna(), None).to_dict(orient="records"),
    }

    job = CSVImportJob(
        farm_id=farm_id,
        cycle_id=cycle_id,
        uploader_id=user_id,
        original_filename=file.filename or "upload.csv",
        storage_path=saved["private_path"],
        file_sha256=sha256,
        row_count=len(df),
        column_count=len(df.columns),
        status="preview",
        column_mapping=column_mapping,
        validation_summary=validation_summary,
    )
    db.session.add(job)
    db.session.commit()

    return {
        "job_id": job.id,
        "status": "preview",
        "row_count": job.row_count,
        "column_count": job.column_count,
        "column_mapping": column_mapping,
        "validation_summary": validation_summary,
    }


def confirm_csv_import(job: CSVImportJob) -> dict:
    if job.status == "imported":
        return {"job_id": job.id, "status": "already_imported", "imported_rows": job.imported_rows}

    try:
        df = pd.read_csv(job.storage_path, nrows=settings.max_csv_rows)
    except Exception as exc:
        job.status = "failed"
        db.session.commit()
        raise ValueError(f"Could not read CSV for import: {exc}")

    mapping = job.column_mapping or {}
    imported = 0
    errors = []

    # Find timestamp column
    ts_col = next((orig for orig, mapped in mapping.items() if mapped == "observed_at"), None)
    if not ts_col and "timestamp" in df.columns:
        ts_col = "timestamp"

    for idx, row in df.iterrows():
        row_num = idx + 2
        # Parse timestamp
        if ts_col and ts_col in row:
            try:
                observed_at = pd.to_datetime(row[ts_col], utc=True).isoformat()
            except Exception:
                observed_at = datetime.now(timezone.utc).isoformat()
        else:
            observed_at = datetime.now(timezone.utc).isoformat()

        for orig_col, parameter in mapping.items():
            if parameter == "observed_at" or orig_col not in row:
                continue
            raw_val = row.get(orig_col)
            if pd.isna(raw_val):
                continue  # Skip nulls — do not replace with zero
            try:
                unit = PARAM_UNITS.get(parameter)
                normalized = validate_and_normalize_observation({
                    "parameter": parameter,
                    "value": raw_val,
                    "unit": unit,
                    "observed_at": observed_at,
                    "source_type": "measured",
                })
                obs = Observation(
                    farm_id=job.farm_id,
                    cycle_id=job.cycle_id,
                    observed_at=datetime.fromisoformat(normalized["observed_at"]),
                    parameter=normalized["parameter"],
                    value_num=normalized.get("value_num"),
                    value_text=normalized.get("value_text"),
                    unit=normalized.get("unit"),
                    source_type="measured",
                    quality_state="confirmed",
                    data_mode="live",
                    original_value=normalized.get("original_value"),
                    original_unit=normalized.get("original_unit"),
                )
                db.session.add(obs)
                imported += 1
            except Exception as exc:
                err = CSVImportError(
                    job_id=job.id,
                    row_number=row_num,
                    column_name=orig_col,
                    error_code="validation_error",
                    error_message=str(exc),
                    raw_value=str(raw_val),
                )
                db.session.add(err)
                errors.append({"row": row_num, "col": orig_col, "error": str(exc)})

    job.status = "imported"
    job.imported_rows = imported
    job.error_rows = len(errors)
    db.session.commit()

    from app.services.gemini_manager import gemini_manager
    gemini_manager.invalidate_farm_cache(job.farm_id)

    return {
        "job_id": job.id,
        "status": "imported",
        "imported_rows": imported,
        "error_rows": len(errors),
        "errors": errors[:20],
    }


def generate_template() -> str:
    rows = [
        ",".join(TEMPLATE_COLUMNS),
        "2026-11-28T09:00:00+03:00,6.2,1.5,750,23.0,28.5,65.0,25.0,0.0,180.0,10.0,15.5,45.2,Example row",
        "2026-11-29T09:00:00+03:00,6.4,1.6,800,23.5,29.0,62.0,20.0,5.0,195.0,8.0,16.1,47.0,",
    ]
    return "\n".join(rows)


def _csv_safe(val: str) -> str:
    """Prevent CSV formula injection on export."""
    if val and val[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + val
    return val


def export_observations_csv(farm_id: str, cycle_id: Optional[str] = None) -> str:
    """Export confirmed observations as CSV. Generated from DB — not raw uploads."""
    q = db.session.query(Observation).filter_by(farm_id=farm_id, data_mode="live")
    if cycle_id:
        q = q.filter(Observation.cycle_id == cycle_id)
    obs = q.order_by(Observation.observed_at.asc()).all()

    rows = [["observed_at", "parameter", "value", "unit", "scope", "source_type", "quality_state"]]
    for o in obs:
        rows.append([
            _csv_safe(o.observed_at.isoformat() if o.observed_at else ""),
            _csv_safe(o.parameter),
            _csv_safe(str(float(o.value_num)) if o.value_num is not None else (o.value_text or "")),
            _csv_safe(o.unit or ""),
            _csv_safe(o.scope or ""),
            _csv_safe(o.source_type or ""),
            _csv_safe(o.quality_state or ""),
        ])

    return "\n".join(",".join(r) for r in rows)
