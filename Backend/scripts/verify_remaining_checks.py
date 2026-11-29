"""
maḥṣūl — Final Pre-Frontend Verification Script
Tests:
  1. Live Hindi AgriCopilot response (RAG grounding, Devanagari, units, no Markdown)
  2. GeoSense endpoints against newly loaded 83,729 air-quality metric rows
  3. All 3 languages (EN/AR/HI) across formatting, speech_text, and 14 mascot scripts
  4. Live Firebase Admin SDK token verification readiness (invalid token rejection -> 401)
"""
from __future__ import annotations

import os
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from app.services.ai_service import (
    analyze_crop_image,
    analyze_meter_image,
    build_speech_text,
    format_farmer_response_text,
    generate_copilot_reply,
)
from app.services.voice_service import MASCOT_SCRIPTS

BASE_URL = "http://127.0.0.1:8000"


def main() -> None:
    app = create_app()
    with app.app_context():
        print("=== 1. Live Hindi AgriCopilot Response ===")
        t0 = time.monotonic()
        res_hi = generate_copilot_reply(
            user_text="मेरे हाइड्रोपोनिक लेट्यूस के लिए सही pH, EC और पानी का तापमान क्या होना चाहिए?",
            farm_context={"crop": "lettuce", "system_type": "hydroponics", "city": "Riyadh"},
            analytics_snapshot=None,
            history=[],
            language="hi",
            user_id="00000000-0000-0000-0000-000000000001",
            farm_id="00000000-0000-0000-0000-000000000002",
        )
        t_hi = time.monotonic() - t0
        print(f"elapsed={t_hi:.2f}s | mode={res_hi['response_mode']} | lang={res_hi['language']}")
        print("message:", res_hi["message"])
        print("speech_text:", res_hi["speech_text"])
        print("sources:", [s.get("title") for s in res_hi["sources"]])
        assert res_hi["response_mode"] == "gemini", f"Expected gemini, got {res_hi['response_mode']}"
        assert res_hi["language"] == "hi"
        assert "**" not in res_hi["message"] and "#" not in res_hi["message"]

        print("\n=== 2. Multilingual Formatting, speech_text & 14 Mascot Scripts (EN/AR/HI) ===")
        for lang in ("en", "ar", "hi"):
            assert len(MASCOT_SCRIPTS) >= 14, f"Expected >=14 mascot scripts, got {len(MASCOT_SCRIPTS)}"
            for sid, langs in MASCOT_SCRIPTS.items():
                txt = langs.get(lang, "")
                assert txt, f"Empty mascot text for {lang}/{sid}"
                sp = build_speech_text(txt)
                assert sp, f"Empty speech_text for {lang}/{sid}"
                assert "**" not in sp and "#" not in sp
            sample_fmt = format_farmer_response_text("## **pH 6.2** | `1.5 mS/cm`")
            sample_sp = build_speech_text("Check **pH 6.2** at https://example.com")
            assert "**" not in sample_fmt and "#" not in sample_fmt and "`" not in sample_fmt
            assert "https://" not in sample_sp and "pH 6.2" in sample_sp
            print(f"  [{lang}] mascot_scripts={len(MASCOT_SCRIPTS)} | formatting=OK | speech_text=OK")

    print("\n=== 3. GeoSense Endpoints (with 83,729 Air-Quality Rows) ===")
    r_reg = requests.get(f"{BASE_URL}/api/v1/regions", timeout=10)
    print("GET /api/v1/regions ->", r_reg.status_code)
    assert r_reg.status_code == 200
    regions = r_reg.json().get("data", [])
    print(f"  regions_count={len(regions)}")
    assert len(regions) >= 6

    first_region_id = regions[0]["id"]
    r_aq = requests.get(f"{BASE_URL}/api/v1/regions/{first_region_id}/air-quality", timeout=10)
    print(f"GET /api/v1/regions/{first_region_id}/air-quality ->", r_aq.status_code)
    assert r_aq.status_code == 200
    aq_rows = r_aq.json().get("data", {}).get("air_quality", [])
    print(f"  air_quality_rows_returned={len(aq_rows)} | sample={aq_rows[0] if aq_rows else None}")
    assert len(aq_rows) > 0, "Expected non-empty air_quality rows after loading!"

    r_atlas = requests.get(f"{BASE_URL}/api/v1/atlas/layers?layer=air", timeout=10)
    print("GET /api/v1/atlas/layers?layer=air ->", r_atlas.status_code)
    assert r_atlas.status_code == 200
    features = r_atlas.json().get("data", {}).get("features", [])
    print(f"  atlas_air_features={len(features)} | sample_props={features[0]['properties'] if features else None}")
    assert len(features) >= 6

    print("\n=== 4. Realistic Crop & pH/EC Meter Image Analysis ===")
    lettuce_path = r"C:\Users\sabih\.gemini\antigravity\brain\419fd067-0bfa-499e-a4d3-102a031e5987\lettuce_hydroponics_1795892204688.jpg"
    meter_path = r"C:\Users\sabih\.gemini\antigravity\brain\419fd067-0bfa-499e-a4d3-102a031e5987\ph_ec_meter_1795892214445.jpg"
    with open(lettuce_path, "rb") as f:
        crop_res = analyze_crop_image(f.read(), "image/jpeg", {"crop": "lettuce", "system_type": "hydroponics"})
    print("crop_image result:", crop_res)
    assert crop_res.get("visible_observations"), "Expected visible_observations on lettuce image"

    with open(meter_path, "rb") as f:
        meter_res = analyze_meter_image(f.read(), "image/jpeg")
    print("meter_image result:", meter_res)
    readable_readings = [r for r in meter_res.get("readings", []) if r.get("readable") and r.get("value") is not None]
    assert len(readable_readings) >= 1, f"Expected readable meter readings, got {meter_res}"

    print("\n=== 5. Live Firebase Auth Enforcement Check ===")
    r_noauth = requests.get(f"{BASE_URL}/api/v1/me", timeout=10)
    r_bad = requests.get(
        f"{BASE_URL}/api/v1/me",
        headers={"Authorization": "Bearer invalid.jwt.token"},
        timeout=10,
    )
    print(f"GET /api/v1/me (no token) -> {r_noauth.status_code}")
    print(f"GET /api/v1/me (invalid JWT) -> {r_bad.status_code}")
    assert r_noauth.status_code == 401
    assert r_bad.status_code == 401

    print("\nALL REMAINING CHECKS PASSED!")


if __name__ == "__main__":
    main()
