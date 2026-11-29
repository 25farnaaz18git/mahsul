"""
maḥṣūl — Unit tests for validation, unit normalization, CSV safety, and core logic
"""
import pytest
from app.services.validation_service import (
    normalize_ec,
    normalize_temperature,
    normalize_volume,
    validate_and_normalize_observation,
)
from app.services.csv_service import _csv_safe


def test_ec_normalization_us_to_ms():
    val, unit = normalize_ec(1800, "µS/cm")
    assert val == pytest.approx(1.8)
    assert unit == "mS/cm"


def test_ec_normalization_rejects_ppm():
    with pytest.raises(ValueError):
        normalize_ec(900, "ppm")


def test_temperature_fahrenheit_to_celsius():
    val, unit = normalize_temperature(77, "F")
    assert val == pytest.approx(25.0)
    assert unit == "°C"


def test_volume_ml_to_litres():
    val, unit = normalize_volume(2500, "mL")
    assert val == pytest.approx(2.5)
    assert unit == "L"


def test_unknown_value_stays_null_not_zero():
    res = validate_and_normalize_observation({"parameter": "ph", "value": None})
    assert res["value_num"] is None


def test_implausible_ph_rejected():
    with pytest.raises(ValueError):
        validate_and_normalize_observation({"parameter": "ph", "value": 18.5})


def test_csv_formula_injection_escaped():
    assert _csv_safe("=CMD()").startswith("'")
    assert _csv_safe("+1+1").startswith("'")
    assert _csv_safe("6.2") == "6.2"
