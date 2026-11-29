"""
maḥṣūl — Weather service (Open-Meteo, NASA POWER)
Free APIs — no key required. Outdoor weather ≠ greenhouse measurement.
"""
from __future__ import annotations
import logging
import time
from datetime import datetime, timezone
from typing import Optional
import requests

logger = logging.getLogger(__name__)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL  = "https://archive-api.open-meteo.com/v1/archive"
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
NASA_POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"

_cache: dict = {}
CACHE_TTL = 1800  # 30 min


def _cached(key: str, fn, ttl: int = CACHE_TTL):
    cached = _cache.get(key)
    if cached and time.time() - cached["ts"] < ttl:
        return cached["data"]
    data = fn()
    _cache[key] = {"ts": time.time(), "data": data}
    return data


def get_forecast(lat: float, lon: float) -> dict:
    """7-day weather forecast from Open-Meteo."""
    def _fetch():
        try:
            resp = requests.get(FORECAST_URL, params={
                "latitude": lat, "longitude": lon,
                "daily": ",".join([
                    "temperature_2m_max", "temperature_2m_min", "temperature_2m_mean",
                    "relative_humidity_2m_max", "relative_humidity_2m_min",
                    "precipitation_sum", "wind_speed_10m_max",
                    "shortwave_radiation_sum", "uv_index_max",
                    "vapour_pressure_deficit_max",
                ]),
                "timezone": "UTC", "forecast_days": 7,
            }, timeout=15)
            resp.raise_for_status()
            d = resp.json()
            d["_meta"] = {
                "source": "Open-Meteo Forecast",
                "issued_at": datetime.now(timezone.utc).isoformat(),
                "outdoor_only": True,
                "disclaimer": "Outdoor weather. Not a greenhouse or reservoir measurement.",
            }
            return d
        except Exception as exc:
            logger.error("Forecast failed: %s", exc)
            return {"error": str(exc), "status": "unavailable"}
    return _cached(f"forecast_{lat:.4f}_{lon:.4f}", _fetch)


def get_historical_climate(lat: float, lon: float, start_date: str, end_date: str) -> dict:
    """Historical daily climate from Open-Meteo Archive."""
    try:
        resp = requests.get(ARCHIVE_URL, params={
            "latitude": lat, "longitude": lon,
            "start_date": start_date, "end_date": end_date,
            "daily": ",".join([
                "temperature_2m_max", "temperature_2m_min", "temperature_2m_mean",
                "relative_humidity_2m_max", "relative_humidity_2m_min", "relative_humidity_2m_mean",
                "precipitation_sum", "wind_speed_10m_max",
                "shortwave_radiation_sum", "vapour_pressure_deficit_max",
                "et0_fao_evapotranspiration",
            ]),
            "timezone": "UTC",
        }, timeout=60)
        resp.raise_for_status()
        d = resp.json()
        d["_meta"] = {
            "source": "Open-Meteo Historical Weather API",
            "data_type": "reanalysis",
            "outdoor_only": True,
        }
        return d
    except Exception as exc:
        logger.error("Historical climate failed: %s", exc)
        return {"error": str(exc), "status": "unavailable"}


def get_nasa_power(lat: float, lon: float, start: str, end: str) -> dict:
    """NASA POWER daily solar & climate data (free, no key)."""
    try:
        resp = requests.get(NASA_POWER_URL, params={
            "parameters": "T2M,T2M_MAX,T2M_MIN,RH2M,PRECTOTCORR,ALLSKY_SFC_SW_DWN,WS10M",
            "community": "AG",
            "longitude": lon, "latitude": lat,
            "start": start.replace("-", ""), "end": end.replace("-", ""),
            "format": "JSON",
        }, timeout=60)
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        logger.error("NASA POWER failed: %s", exc)
        return {"error": str(exc), "status": "unavailable"}


def geocode_city(city: str, country: str = "SA") -> Optional[dict]:
    try:
        resp = requests.get(GEOCODING_URL, params={
            "name": city, "count": 10, "language": "en", "format": "json"
        }, timeout=10)
        resp.raise_for_status()
        for r in resp.json().get("results", []):
            if r.get("country_code", "").upper() == country.upper():
                return {
                    "city": r.get("name"),
                    "country": r.get("country"),
                    "latitude": r["latitude"],
                    "longitude": r["longitude"],
                    "elevation": r.get("elevation"),
                }
        return None
    except Exception as exc:
        logger.error("Geocoding failed for %s: %s", city, exc)
        return None
