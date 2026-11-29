"""
maḥṣūl — Live Gemini API & Multi-Key Manager Verification
Never logs or prints raw API key values.
Run: .venv\\Scripts\\python.exe scripts\\verify_gemini_live.py
"""
from __future__ import annotations

import io
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image

from app import create_app
from app.services.ai_service import (
    analyze_crop_image,
    analyze_meter_image,
    extract_observations_from_text,
    generate_copilot_reply,
)
from app.services.gemini_manager import gemini_manager


def _make_test_png_bytes(color=(34, 139, 34)) -> bytes:
    img = Image.new("RGB", (64, 64), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def main() -> None:
    app = create_app()
    with app.app_context():
        print("=== 1. GeminiCredentialManager Health Summary ===")
        print("has_configured_keys:", gemini_manager.has_configured_keys())
        print("health_summary:", gemini_manager.get_health_summary())

        test_user_id = "00000000-0000-0000-0000-000000000001"
        test_farm_id = "00000000-0000-0000-0000-000000000002"

        print("\n=== 2. Live generate_copilot_reply (EN) ===")
        t0 = time.monotonic()
        res_en = generate_copilot_reply(
            user_text="What pH and EC range should I maintain for hydroponic lettuce in Riyadh?",
            farm_context={"crop": "lettuce", "system_type": "hydroponics", "city": "Riyadh"},
            analytics_snapshot=None,
            history=[],
            language="en",
            user_id=test_user_id,
            farm_id=test_farm_id,
        )
        t_en = time.monotonic() - t0
        print(f"elapsed={t_en:.2f}s | response_mode={res_en.get('response_mode')} | language={res_en.get('language')}")
        print("message:", res_en.get("message"))
        print("sources:", [s.get("title") for s in res_en.get("sources", [])])

        print("\n=== 3. Cache Hit Verification (identical EN query) ===")
        t0 = time.monotonic()
        res_cached = generate_copilot_reply(
            user_text="What pH and EC range should I maintain for hydroponic lettuce in Riyadh?",
            farm_context={"crop": "lettuce", "system_type": "hydroponics", "city": "Riyadh"},
            analytics_snapshot=None,
            history=[],
            language="en",
            user_id=test_user_id,
            farm_id=test_farm_id,
        )
        t_cached = time.monotonic() - t0
        print(f"elapsed={t_cached:.4f}s | response_mode={res_cached.get('response_mode')} | same_message={res_cached.get('message') == res_en.get('message')}")

        print("\n=== 4. Cache Invalidation Verification ===")
        gemini_manager.invalidate_farm_cache(test_farm_id)
        t0 = time.monotonic()
        res_after_inv = generate_copilot_reply(
            user_text="What pH and EC range should I maintain for hydroponic lettuce in Riyadh?",
            farm_context={"crop": "lettuce", "system_type": "hydroponics", "city": "Riyadh"},
            analytics_snapshot=None,
            history=[],
            language="en",
            user_id=test_user_id,
            farm_id=test_farm_id,
        )
        t_inv = time.monotonic() - t0
        print(f"elapsed={t_inv:.2f}s | response_mode={res_after_inv.get('response_mode')}")

        print("\n=== 5. Live generate_copilot_reply (AR) ===")
        res_ar = generate_copilot_reply(
            user_text="ما هي درجة الحموضة المناسبة للخس في الزراعة المائية؟",
            farm_context={"crop": "lettuce", "system_type": "hydroponics", "city": "Dammam"},
            analytics_snapshot=None,
            history=[],
            language="ar",
            user_id=test_user_id,
            farm_id=test_farm_id,
        )
        print(f"response_mode={res_ar.get('response_mode')} | language={res_ar.get('language')}")
        print("message:", res_ar.get("message"))

        print("\n=== 6. Live extract_observations_from_text ===")
        ext = extract_observations_from_text(
            text="Today reservoir pH is 6.1, EC is 1.6 mS/cm, and water temperature is 21.5 C.",
            farm_context={"crop": "lettuce", "system_type": "hydroponics", "city": "Riyadh"},
            language="en",
        )
        print("extraction:", ext)

        print("\n=== 7. Live analyze_crop_image & analyze_meter_image ===")
        png_bytes = _make_test_png_bytes()
        crop_img = analyze_crop_image(
            image_bytes=png_bytes,
            mime_type="image/png",
            farm_context={"crop": "lettuce", "system_type": "hydroponics"},
        )
        print("crop_image:", crop_img)
        meter_img = analyze_meter_image(
            image_bytes=png_bytes,
            mime_type="image/png",
        )
        print("meter_image:", meter_img)

        print("\n=== 8. Post-test GeminiCredentialManager Health Summary ===")
        print("health_summary:", gemini_manager.get_health_summary())


if __name__ == "__main__":
    main()
