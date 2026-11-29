"""
maḥṣūl — Seed regional climate, air quality, water quality, and dataset registry into PostgreSQL.
Run AFTER scripts/setup_postgres.sql, .env configuration, and scripts/seed_reference_data.py.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import text

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app import create_app
from app.database.connection import db
from app.database.models import (
    DatasetRegistry,
    ModelRegistry,
    RegionalAirQuality,
    RegionalClimate,
    RegionalLocation,
    WaterSourceProfile,
)


def main():
    app = create_app()
    with app.app_context():
        active_db = db.session.execute(text("SELECT current_database()")).scalar()
        if active_db != "mahsul_db":
            raise RuntimeError(f"Safety abort: active database is '{active_db}', expected 'mahsul_db'.")
        # 1. Load consolidated dataset registry
        reg_path = BASE_DIR / "data" / "registry" / "consolidated_registry.json"
        if reg_path.exists():
            entries = json.loads(reg_path.read_text(encoding="utf-8"))
            for e in entries:
                existing = db.session.query(DatasetRegistry).filter_by(dataset_id=e["dataset_id"]).first()
                if not existing:
                    db.session.add(DatasetRegistry(
                        dataset_id=e["dataset_id"],
                        name=e["name"],
                        source_url=e.get("source_url"),
                        doi=e.get("doi"),
                        license=e.get("license"),
                        version=e.get("version"),
                        file_sha256=e.get("file_sha256"),
                        geographical_coverage=e.get("geographical_coverage"),
                        temporal_coverage=e.get("temporal_coverage"),
                        row_count=e.get("row_count"),
                        column_count=e.get("column_count"),
                        available_features=e.get("features"),
                        known_limitations=e.get("known_limitations"),
                        processing_status=e.get("processing_status", "registered"),
                    ))
            db.session.commit()
            print(f"Synced {len(entries)} datasets into dataset_registry.")

        # 2. Load Eastern Province Groundwater reference (Nature 2024)
        dammam = db.session.query(RegionalLocation).filter_by(city="Dammam").first()
        gw_csv = BASE_DIR / "data" / "regional" / "eastern_province_groundwater_table1.csv"
        if dammam and gw_csv.exists():
            df_gw = pd.read_csv(gw_csv)
            for _, row in df_gw.iterrows():
                param = str(row["Parameters"]).strip().lower()
                if param not in ("ec", "tds"):
                    continue
                unit = "µS/cm" if param == "ec" else "mg/L"
                exists = db.session.query(WaterSourceProfile).filter_by(
                    location_id=dammam.id, source_type="groundwater", parameter=param
                ).first()
                if not exists:
                    db.session.add(WaterSourceProfile(
                        location_id=dammam.id,
                        source_type="groundwater",
                        parameter=param,
                        value=float(row["Mean"]),
                        min_value=float(row["Minimum"]),
                        max_value=float(row["Maximum"]),
                        unit=unit,
                        basis="Nature Sci Rep 2024 (s41598-024-70610-4)",
                    ))
            db.session.commit()
            print("Seeded Eastern Province groundwater reference for Dammam.")

        # 3. Sync trained ML model manifests into model_registry
        for mf_path in (BASE_DIR / "models").glob("*_manifest.json"):
            mf = json.loads(mf_path.read_text(encoding="utf-8"))
            mid = mf.get("model_id")
            ver = mf.get("version", "1.0.0")
            if mid and not db.session.query(ModelRegistry).filter_by(model_id=mid, version=ver).first():
                db.session.add(ModelRegistry(
                    model_id=mid,
                    version=ver,
                    task="biomass_prediction",
                    system_type=mf.get("system_type", "hydroponics"),
                    crop=", ".join(mf.get("supported_crops", [])),
                    supported_domain={"features": mf.get("features"), "domain": mf.get("domain"), "limitations": mf.get("limitations")},
                    metrics_json=mf.get("metrics"),
                    validation_status="validated",
                    is_active=True,
                ))
        db.session.commit()
        print("Synced model manifests into model_registry.")

        # 4. Load 2016-2025 daily climate for all 6 cities (idempotent)
        clim_csv = BASE_DIR / "data" / "regional" / "saudi_climate_2016_2025.csv"
        if clim_csv.exists() and db.session.query(RegionalClimate).count() == 0:
            locs = {l.city: l.id for l in db.session.query(RegionalLocation).all()}
            df_c = pd.read_csv(clim_csv)
            inserted = 0
            for _, row in df_c.iterrows():
                lid = locs.get(row["city"])
                if not lid:
                    continue
                dt = datetime.fromisoformat(str(row["time"])).replace(tzinfo=timezone.utc)
                for metric, unit in [
                    ("temperature_2m_max", "°C"),
                    ("temperature_2m_min", "°C"),
                    ("relative_humidity_2m_mean", "%"),
                    ("vapour_pressure_deficit_max", "kPa"),
                    ("et0_fao_evapotranspiration", "mm"),
                ]:
                    val = row.get(metric)
                    if pd.isna(val):
                        continue
                    db.session.add(RegionalClimate(
                        location_id=lid, at=dt, metric=metric, value=float(val), unit=unit
                    ))
                    inserted += 1
                if inserted % 5000 == 0 and inserted > 0:
                    db.session.commit()
            db.session.commit()
            print(f"Loaded {inserted} regional climate records into PostgreSQL.")

        # 5. Load regional air quality & dust for all 6 cities (idempotent)
        air_csv = BASE_DIR / "data" / "regional" / "saudi_air_quality.csv"
        if air_csv.exists() and db.session.query(RegionalAirQuality).count() == 0:
            locs = {l.city: l.id for l in db.session.query(RegionalLocation).all()}
            ds_air = db.session.query(DatasetRegistry).filter(
                DatasetRegistry.name.ilike("%Air Quality%")
            ).first()
            source_id = ds_air.id if ds_air else None
            df_a = pd.read_csv(air_csv)
            metric_map = [
                ("pm10", "pm10", "µg/m³"),
                ("pm2_5", "pm25", "µg/m³"),
                ("ozone", "ozone", "µg/m³"),
                ("nitrogen_dioxide", "no2", "µg/m³"),
                ("sulphur_dioxide", "so2", "µg/m³"),
                ("dust", "dust", "µg/m³"),
            ]
            batch = []
            inserted_air = 0
            for _, row in df_a.iterrows():
                lid = locs.get(row["city"])
                if not lid:
                    continue
                dt = datetime.fromisoformat(str(row["time"])).replace(tzinfo=timezone.utc)
                for csv_col, db_metric, unit in metric_map:
                    val = row.get(csv_col)
                    if pd.isna(val):
                        continue
                    batch.append({
                        "location_id": lid,
                        "source_id": source_id,
                        "at": dt,
                        "metric": db_metric,
                        "value": float(val),
                        "unit": unit,
                    })
                if len(batch) >= 5000:
                    db.session.bulk_insert_mappings(RegionalAirQuality, batch)
                    db.session.commit()
                    inserted_air += len(batch)
                    batch.clear()
            if batch:
                db.session.bulk_insert_mappings(RegionalAirQuality, batch)
                db.session.commit()
                inserted_air += len(batch)
            print(f"Loaded {inserted_air} regional air-quality metric rows into PostgreSQL.")


if __name__ == "__main__":
    main()
