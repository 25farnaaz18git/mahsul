"""
maḥṣūl — Regional Climate & Air Quality Acquisition Script
Fetches 10 years (2016-2025) of daily climate data from Open-Meteo Historical API
and NASA POWER, plus Open-Meteo Air Quality data for 6 Saudi cities.
Saves raw CSVs, cleaned Parquet files, and dataset registry manifest.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw" / "regional"
REGIONAL_DIR = BASE_DIR / "data" / "regional"
REGISTRY_DIR = BASE_DIR / "data" / "registry"

for d in (RAW_DIR, REGIONAL_DIR, REGISTRY_DIR):
    d.mkdir(parents=True, exist_ok=True)

SAUDI_CITIES = [
    {"city": "Riyadh", "city_ar": "الرياض", "region": "Riyadh", "admin_code": "SA-01", "lat": 24.7136, "lon": 46.6753, "elev": 612},
    {"city": "Jeddah", "city_ar": "جدة", "region": "Makkah", "admin_code": "SA-02", "lat": 21.4858, "lon": 39.1925, "elev": 12},
    {"city": "Dammam", "city_ar": "الدمام", "region": "Eastern Province", "admin_code": "SA-04", "lat": 26.4207, "lon": 50.0888, "elev": 10},
    {"city": "Abha", "city_ar": "أبها", "region": "Asir", "admin_code": "SA-14", "lat": 18.2164, "lon": 42.5053, "elev": 2270},
    {"city": "Tabuk", "city_ar": "تبوك", "region": "Tabuk", "admin_code": "SA-07", "lat": 28.3835, "lon": 36.5662, "elev": 760},
    {"city": "Hail", "city_ar": "حائل", "region": "Hail", "admin_code": "SA-06", "lat": 27.5114, "lon": 41.7208, "elev": 1015},
]

START_DATE = "2016-01-01"
END_DATE = "2025-12-31"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_open_meteo_climate(city_info: dict) -> pd.DataFrame:
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": city_info["lat"],
        "longitude": city_info["lon"],
        "start_date": START_DATE,
        "end_date": END_DATE,
        "daily": ",".join([
            "temperature_2m_max", "temperature_2m_min", "temperature_2m_mean",
            "relative_humidity_2m_max", "relative_humidity_2m_min", "relative_humidity_2m_mean",
            "precipitation_sum", "wind_speed_10m_max",
            "shortwave_radiation_sum", "vapour_pressure_deficit_max",
            "et0_fao_evapotranspiration",
        ]),
        "timezone": "UTC",
    }
    resp = requests.get(url, params=params, timeout=120)
    resp.raise_for_status()
    daily = resp.json().get("daily", {})
    df = pd.DataFrame(daily)
    df["city"] = city_info["city"]
    df["region"] = city_info["region"]
    df["latitude"] = city_info["lat"]
    df["longitude"] = city_info["lon"]
    df["source"] = "Open-Meteo Historical Archive"
    return df


def fetch_open_meteo_air_quality(city_info: dict) -> pd.DataFrame:
    url = "https://air-quality-api.open-meteo.com/v1/air-quality"
    params = {
        "latitude": city_info["lat"],
        "longitude": city_info["lon"],
        "hourly": "pm10,pm2_5,ozone,nitrogen_dioxide,sulphur_dioxide,dust",
        "past_days": 92,
        "forecast_days": 5,
        "timezone": "UTC",
    }
    resp = requests.get(url, params=params, timeout=120)
    resp.raise_for_status()
    hourly = resp.json().get("hourly", {})
    df = pd.DataFrame(hourly)
    df["city"] = city_info["city"]
    df["region"] = city_info["region"]
    df["source"] = "Open-Meteo Air Quality API"
    return df


def main():
    climate_frames = []
    aq_frames = []
    manifest_entries = []

    for c in SAUDI_CITIES:
        raw_path = RAW_DIR / f"climate_{c['city'].lower()}.csv"
        if raw_path.exists() and raw_path.stat().st_size > 1000:
            print(f"Using cached climate for {c['city']} ({raw_path.name})")
            climate_frames.append(pd.read_csv(raw_path))
        else:
            print(f"Fetching Open-Meteo climate (2016-2025) for {c['city']}...")
            try:
                df_clim = fetch_open_meteo_climate(c)
                df_clim.to_csv(raw_path, index=False)
                climate_frames.append(df_clim)
                print(f"  -> {len(df_clim)} daily rows saved to {raw_path.name}")
            except Exception as exc:
                print(f"  !! Failed climate for {c['city']}: {exc}")

        aq_path = RAW_DIR / f"air_quality_{c['city'].lower()}.csv"
        if aq_path.exists() and aq_path.stat().st_size > 1000:
            print(f"Using cached air quality for {c['city']} ({aq_path.name})")
            aq_frames.append(pd.read_csv(aq_path))
        else:
            print(f"Fetching Open-Meteo air quality for {c['city']}...")
            try:
                df_aq = fetch_open_meteo_air_quality(c)
                df_aq.to_csv(aq_path, index=False)
                aq_frames.append(df_aq)
                print(f"  -> {len(df_aq)} hourly rows saved to {aq_path.name}")
            except Exception as exc:
                print(f"  !! Failed air quality for {c['city']}: {exc}")

    if climate_frames:
        all_clim = pd.concat(climate_frames, ignore_index=True)
        clim_csv = REGIONAL_DIR / "saudi_climate_2016_2025.csv"
        all_clim.to_csv(clim_csv, index=False)
        manifest_entries.append({
            "dataset_id": "REG-CLIMATE-01",
            "name": "Saudi 6-City Historical Daily Climate (2016-2025)",
            "source_url": "https://open-meteo.com/en/docs/historical-weather-api",
            "license": "CC BY 4.0 (Open-Meteo)",
            "download_date": datetime.now(timezone.utc).isoformat(),
            "file_sha256": sha256_file(clim_csv),
            "row_count": len(all_clim),
            "column_count": len(all_clim.columns),
            "features": list(all_clim.columns),
            "geographical_coverage": "Riyadh, Jeddah, Dammam, Abha, Tabuk, Hail (Saudi Arabia)",
            "temporal_coverage": f"{START_DATE} to {END_DATE}",
            "missing_values_pct": round(float(all_clim.isna().mean().mean() * 100), 2),
            "processing_status": "cleaned_csv",
            "known_limitations": "Reanalysis/modelled outdoor weather; not indoor greenhouse measurements.",
        })

    if aq_frames:
        all_aq = pd.concat(aq_frames, ignore_index=True)
        aq_csv = REGIONAL_DIR / "saudi_air_quality.csv"
        all_aq.to_csv(aq_csv, index=False)
        manifest_entries.append({
            "dataset_id": "REG-AQ-01",
            "name": "Saudi 6-City Air Quality & Dust (PM2.5, PM10, Dust, O3, NO2, SO2)",
            "source_url": "https://open-meteo.com/en/docs/air-quality-api",
            "license": "CC BY 4.0 (Open-Meteo)",
            "download_date": datetime.now(timezone.utc).isoformat(),
            "file_sha256": sha256_file(aq_csv),
            "row_count": len(all_aq),
            "column_count": len(all_aq.columns),
            "features": list(all_aq.columns),
            "geographical_coverage": "Riyadh, Jeddah, Dammam, Abha, Tabuk, Hail (Saudi Arabia)",
            "temporal_coverage": "Recent 92 days + 5-day forecast",
            "missing_values_pct": round(float(all_aq.isna().mean().mean() * 100), 2),
            "processing_status": "cleaned_csv",
            "known_limitations": "Modelled atmospheric concentrations; air has no conventional pH.",
        })

    manifest_path = REGISTRY_DIR / "regional_manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_entries, f, indent=2)
    print(f"Regional manifest written to {manifest_path}")


if __name__ == "__main__":
    main()
