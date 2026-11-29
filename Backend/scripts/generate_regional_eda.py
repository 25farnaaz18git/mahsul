"""
maḥṣūl — Regional Climate & Air Quality EDA Summary
Computes exact descriptive statistics per Saudi city from 2016-2025 Open-Meteo data.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
REGIONAL_DIR = BASE_DIR / "data" / "regional"
EDA_DIR = BASE_DIR / "reports" / "eda"
EDA_DIR.mkdir(parents=True, exist_ok=True)


def main():
    clim = pd.read_csv(REGIONAL_DIR / "saudi_climate_2016_2025.csv")
    aq = pd.read_csv(REGIONAL_DIR / "saudi_air_quality.csv")

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "climate_total_rows": int(len(clim)),
        "air_quality_total_rows": int(len(aq)),
        "cities": {},
    }

    for city, grp in clim.groupby("city"):
        aq_city = aq[aq["city"] == city]
        summary["cities"][city] = {
            "climate_days": int(len(grp)),
            "temp_max_mean_c": round(float(grp["temperature_2m_max"].mean()), 2),
            "temp_max_abs_c": round(float(grp["temperature_2m_max"].max()), 2),
            "temp_min_mean_c": round(float(grp["temperature_2m_min"].mean()), 2),
            "rh_mean_pct": round(float(grp["relative_humidity_2m_mean"].mean()), 2),
            "vpd_max_mean_kpa": round(float(grp["vapour_pressure_deficit_max"].mean()), 2),
            "et0_mean_mm_day": round(float(grp["et0_fao_evapotranspiration"].mean()), 2),
            "heat_days_gte_40c_total_10yr": int((grp["temperature_2m_max"] >= 40.0).sum()),
            "pm10_mean_ug_m3": round(float(aq_city["pm10"].mean()), 2) if len(aq_city) else None,
            "pm25_mean_ug_m3": round(float(aq_city["pm2_5"].mean()), 2) if len(aq_city) else None,
            "dust_mean_ug_m3": round(float(aq_city["dust"].mean()), 2) if len(aq_city) else None,
        }

    out = EDA_DIR / "saudi_regional_eda.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary["cities"], indent=2))


if __name__ == "__main__":
    main()
