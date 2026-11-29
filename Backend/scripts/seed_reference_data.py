"""
maḥṣūl — Seed Saudi regions, 6 initial cities, sourced crop profiles,
and published regional water chemistry reference profiles into PostgreSQL.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import text

from app import create_app
from app.database.connection import db
from app.database.models import CropProfile, Region, RegionalLocation, WaterSourceProfile

CITIES = [
    {"city": "Riyadh", "city_ar": "الرياض", "region": "Riyadh", "region_ar": "منطقة الرياض", "admin_code": "SA-01", "lat": 24.7136, "lon": 46.6753, "elev": 612},
    {"city": "Jeddah", "city_ar": "جدة", "region": "Makkah", "region_ar": "منطقة مكة المكرمة", "admin_code": "SA-02", "lat": 21.4858, "lon": 39.1925, "elev": 12},
    {"city": "Dammam", "city_ar": "الدمام", "region": "Eastern Province", "region_ar": "المنطقة الشرقية", "admin_code": "SA-04", "lat": 26.4207, "lon": 50.0888, "elev": 10},
    {"city": "Abha", "city_ar": "أبها", "region": "Asir", "region_ar": "منطقة عسير", "admin_code": "SA-14", "lat": 18.2164, "lon": 42.5053, "elev": 2270},
    {"city": "Tabuk", "city_ar": "تبوك", "region": "Tabuk", "region_ar": "منطقة تبوك", "admin_code": "SA-07", "lat": 28.3835, "lon": 36.5662, "elev": 760},
    {"city": "Hail", "city_ar": "حائل", "region": "Hail", "region_ar": "منطقة حائل", "admin_code": "SA-06", "lat": 27.5114, "lon": 41.7208, "elev": 1015},
]

CROP_PROFILES = [
    # Lettuce — Hydroponics (stage-specific + general, OSU Extension / UF-IFAS)
    ("lettuce", "hydroponics", "seedling", "ec", 0.6, 0.9, 1.1, "mS/cm", "https://ask.ifas.ufl.edu/publication/hs1422"),
    ("lettuce", "hydroponics", "seedling", "ph", 5.8, 6.0, 6.5, "", "https://ask.ifas.ufl.edu/publication/hs1422"),
    ("lettuce", "hydroponics", "seedling", "water_temp", 18.0, 20.0, 23.0, "°C", "https://ask.ifas.ufl.edu/publication/hs1422"),
    ("lettuce", "hydroponics", "vegetative", "ec", 1.2, 1.5, 1.8, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("lettuce", "hydroponics", "vegetative", "ph", 5.8, 6.2, 6.8, "", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("lettuce", "hydroponics", "vegetative", "water_temp", 18.0, 20.0, 24.0, "°C", "https://ask.ifas.ufl.edu/publication/hs1422"),
    ("lettuce", "hydroponics", "general", "ph", 5.8, 6.2, 6.8, "", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("lettuce", "hydroponics", "general", "ec", 1.2, 1.5, 1.8, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("lettuce", "hydroponics", "general", "water_temp", 18.0, 20.0, 24.0, "°C", "https://ask.ifas.ufl.edu/publication/hs1422"),
    # Lettuce — Aeroponics (tighter misting & EC bounds)
    ("lettuce", "aeroponics", "seedling", "ec", 0.5, 0.8, 1.0, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("lettuce", "aeroponics", "vegetative", "ec", 1.0, 1.4, 1.8, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("lettuce", "aeroponics", "general", "ph", 5.8, 6.2, 6.5, "", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("lettuce", "aeroponics", "general", "ec", 1.0, 1.4, 1.8, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("lettuce", "aeroponics", "general", "water_temp", 18.0, 20.0, 23.0, "°C", "https://ask.ifas.ufl.edu/publication/hs1422"),
    # Basil
    ("basil", "hydroponics", "seedling", "ec", 0.6, 0.8, 1.0, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("basil", "hydroponics", "vegetative", "ec", 1.0, 1.3, 1.6, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("basil", "hydroponics", "general", "ph", 5.5, 5.8, 6.2, "", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("basil", "hydroponics", "general", "ec", 1.0, 1.3, 1.6, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("basil", "hydroponics", "general", "water_temp", 20.0, 22.0, 26.0, "°C", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    # Tomato (vegetative vs fruiting stage differences)
    ("tomato", "hydroponics", "vegetative", "ec", 1.8, 2.2, 2.6, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("tomato", "hydroponics", "fruiting", "ec", 2.5, 3.2, 4.0, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("tomato", "hydroponics", "general", "ph", 5.8, 6.2, 6.5, "", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("tomato", "hydroponics", "general", "ec", 2.0, 2.8, 4.0, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("tomato", "hydroponics", "general", "water_temp", 18.0, 21.0, 25.0, "°C", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    # Strawberry
    ("strawberry", "hydroponics", "vegetative", "ec", 1.0, 1.3, 1.6, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("strawberry", "hydroponics", "fruiting", "ec", 1.5, 1.8, 2.2, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("strawberry", "hydroponics", "general", "ph", 5.5, 5.8, 6.2, "", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("strawberry", "hydroponics", "general", "ec", 1.2, 1.6, 2.2, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("strawberry", "hydroponics", "general", "water_temp", 16.0, 19.0, 22.0, "°C", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    # Spinach
    ("spinach", "hydroponics", "general", "ph", 6.0, 6.4, 7.0, "", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("spinach", "hydroponics", "general", "ec", 1.6, 2.0, 2.3, "mS/cm", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
    ("spinach", "hydroponics", "general", "water_temp", 16.0, 18.0, 22.0, "°C", "https://extension.okstate.edu/fact-sheets/electrical-conductivity-and-ph-guide-for-hydroponics"),
]


def seed():
    app = create_app()
    with app.app_context():
        active_db = db.session.execute(text("SELECT current_database()")).scalar()
        if active_db != "mahsul_db":
            raise RuntimeError(f"Safety abort: active database is '{active_db}', expected 'mahsul_db'.")
        for c in CITIES:
            reg = db.session.query(Region).filter_by(admin_code=c["admin_code"]).first()
            if not reg:
                reg = Region(name=c["region"], name_ar=c["region_ar"], country="SA", admin_code=c["admin_code"])
                db.session.add(reg)
                db.session.flush()

            loc = db.session.query(RegionalLocation).filter_by(city=c["city"]).first()
            if not loc:
                loc = RegionalLocation(
                    region_id=reg.id,
                    city=c["city"],
                    city_ar=c["city_ar"],
                    country="SA",
                    latitude=c["lat"],
                    longitude=c["lon"],
                    elevation_m=c["elev"],
                )
                db.session.add(loc)

        for crop, sys_t, stage, param, lo, tgt, hi, unit, url in CROP_PROFILES:
            exists = db.session.query(CropProfile).filter_by(
                crop=crop, system_type=sys_t, stage=stage, parameter=param
            ).first()
            if not exists:
                db.session.add(CropProfile(
                    crop=crop, system_type=sys_t, stage=stage, parameter=param,
                    min_value=lo, target_value=tgt, max_value=hi, unit=unit, source_url=url,
                ))

        db.session.commit()
        print("Seeded 6 Saudi regions/locations and reference crop profiles.")


if __name__ == "__main__":
    seed()
