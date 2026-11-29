"""
maḥṣūl — Validation and unit normalization service
Deterministic canonicalization. No LLM involvement.
"""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional

PLAUSIBLE_RANGES = {
    "ph": (0.0, 14.0),
    "ec": (0.0, 20.0),
    "tds": (0.0, 15000.0),
    "water_temp": (0.0, 60.0),
    "air_temp": (-10.0, 60.0),
    "humidity": (0.0, 100.0),
    "plant_height": (0.0, 300.0),
    "biomass": (0.0, 5000.0),
    "harvest_weight": (0.0, 1000.0),
}

CANONICAL_UNITS = {
    "ec": "mS/cm",
    "tds": "mg/L",
    "water_temp": "°C",
    "air_temp": "°C",
    "humidity": "%",
    "water_added": "L",
    "water_discharged": "L",
    "water_recovered": "L",
    "reservoir_volume_initial": "L",
    "reservoir_volume_current": "L",
    "nutrients_added": "g",
    "plant_height": "cm",
    "biomass": "g",
    "harvest_weight": "kg",
    "ppfd": "µmol/m²/s",
    "dli": "mol/m²/d",
    "photoperiod": "h/day",
    "dissolved_oxygen": "mg/L",
    "n": "mg/L",
    "p": "mg/L",
    "k": "mg/L",
    "ca": "mg/L",
    "mg": "mg/L",
    "s": "mg/L",
    "longest_leaf_mm": "mm",
    "widest_leaf_mm": "mm",
    "head_width_mm": "mm",
    "leaf_number": "count",
    "alkalinity": "mg/L as CaCO3",
    "hardness": "mg/L as CaCO3",
}

TEXT_STATUS_PARAMETERS = {"pump_status", "mist_status", "notes"}


def normalize_ec(value: float, unit: str) -> tuple[float, str]:
    u = unit.lower().replace(" ", "")
    if u in ("µs/cm", "us/cm", "microsiemens/cm", "μs/cm", "us/cm"):
        return value / 1000.0, "mS/cm"
    if u in ("ms/cm", "millisiemens/cm", "ds/m"):
        return value, "mS/cm"
    raise ValueError(
        f"Cannot auto-convert EC from '{unit}'. Please enter in mS/cm or µS/cm."
    )


def normalize_temperature(value: float, unit: str) -> tuple[float, str]:
    u = unit.lower().strip()
    if u in ("°f", "f", "fahrenheit"):
        return (value - 32) * 5 / 9, "°C"
    if u in ("°c", "c", "celsius", "°c"):
        return value, "°C"
    raise ValueError(f"Unknown temperature unit: '{unit}'")


def normalize_volume(value: float, unit: str) -> tuple[float, str]:
    u = unit.lower().strip()
    if u in ("l", "litre", "liter", "litres", "liters"):
        return value, "L"
    if u in ("ml", "millilitre", "milliliter", "ml"):
        return value / 1000.0, "L"
    if u in ("m3", "m³", "cubic meter", "cubic metre"):
        return value * 1000.0, "L"
    if u in ("us gal", "usgal", "gallon", "gallons", "gal"):
        return value * 3.785411784, "L"
    raise ValueError(f"Cannot convert volume from '{unit}'. Use L or mL.")


def validate_and_normalize_observation(raw: dict) -> dict:
    """
    Validate and normalize a single observation.
    Returns normalized dict. Raises ValueError on failure.
    Unknown values stay null — never replaced with zero.
    """
    parameter = str(raw.get("parameter", "")).lower().strip()
    if not parameter:
        raise ValueError("'parameter' is required")

    value = raw.get("value_num") if raw.get("value_num") is not None else raw.get("value")
    unit = str(raw.get("unit") or "").strip()

    observed_at_str = raw.get("observed_at")
    if not observed_at_str:
        observed_at = datetime.now(timezone.utc)
    else:
        try:
            observed_at = datetime.fromisoformat(str(observed_at_str).replace("Z", "+00:00"))
            if observed_at.tzinfo is None:
                observed_at = observed_at.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            raise ValueError(f"Invalid observed_at format: '{observed_at_str}'")

    result = {
        "parameter": parameter,
        "observed_at": observed_at.isoformat(),
        "scope": raw.get("scope"),
        "source_type": raw.get("source_type", "reported"),
        "original_value": value,
        "original_unit": unit or None,
        "value_num": None,
        "unit": unit or CANONICAL_UNITS.get(parameter),
    }

    if value is None:
        return result

    # Handle text-only parameters (pump_status, mist_status, notes, any non-numeric string)
    if parameter in TEXT_STATUS_PARAMETERS:
        text_val = str(value).strip()
        if not text_val:
            return result
        try:
            num_val = float(text_val)
            result["value_num"] = num_val
            result["value_text"] = text_val
        except ValueError:
            result["value_text"] = text_val
        return result

    # Try numeric coercion — if it fails for a non-text param, store as text and skip DB numeric column
    try:
        value = float(value)
    except (TypeError, ValueError):
        # Non-numeric value for a numeric parameter — store as text, skip value_num
        text_val = str(value).strip()
        if text_val:
            result["value_text"] = text_val
        return result

    original_value = value
    original_unit = unit

    # Unit normalization
    if parameter == "ec" and unit:
        value, unit = normalize_ec(value, unit)
    elif parameter in ("water_temp", "air_temp") and unit:
        value, unit = normalize_temperature(value, unit)
    elif parameter in ("water_added", "water_discharged", "water_recovered",
                       "reservoir_volume_initial", "reservoir_volume_current") and unit:
        value, unit = normalize_volume(value, unit)

    # Plausible range check — flag but preserve genuine anomalies
    if parameter in PLAUSIBLE_RANGES:
        lo, hi = PLAUSIBLE_RANGES[parameter]
        if not (lo <= value <= hi):
            raise ValueError(
                f"'{parameter}' value {value} outside plausible range [{lo}, {hi}]. "
                "Check measurement units or verify reading."
            )

    result["value_num"] = value
    result["unit"] = unit or CANONICAL_UNITS.get(parameter) or original_unit
    result["original_value"] = original_value
    result["original_unit"] = original_unit

    return result
