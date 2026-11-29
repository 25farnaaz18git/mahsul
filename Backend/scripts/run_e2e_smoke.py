"""
mahsul - End-to-End Local Integration Smoke Test (no external network required).
Verifies PostgreSQL (mahsul_db), PostGIS, seeded data, Firebase init,
auth enforcement, voice status/mascot/validation endpoints, and AgriCopilot voice_mode.
Run with: .venv/Scripts/python.exe scripts/run_e2e_smoke.py
"""
from __future__ import annotations

import io
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import text
from app import create_app
from app.core import firebase_auth
from app.database.connection import db
from app.database.models import (
    CropProfile,
    DatasetRegistry,
    ModelRegistry,
    Region,
    RegionalClimate,
    RegionalLocation,
)

results = []


def _assert(cond, msg="Assertion failed"):
    if not cond:
        raise AssertionError(msg)


def check(label, fn):
    try:
        fn()
        print(f"  [PASS]  {label}")
        results.append((label, True))
    except Exception as exc:
        print(f"  [FAIL]  {label}: {exc}")
        results.append((label, False))


app = create_app()

with app.app_context():
    print("\n-- 1. Database & PostGIS Verification --")

    def _db_check():
        dbname = db.session.execute(text("SELECT current_database()")).scalar()
        _assert(dbname == "mahsul_db", f"Expected mahsul_db, got {dbname}")
        postgis = db.session.execute(text("SELECT PostGIS_Version()")).scalar()
        _assert(postgis and "3." in postgis, f"Unexpected PostGIS version: {postgis}")
        print(f"         db={dbname} | postgis={postgis.split()[0]}")

    check("Connected exclusively to mahsul_db with PostGIS", _db_check)

    def _seed_counts():
        regions = db.session.query(Region).count()
        cities = db.session.query(RegionalLocation).count()
        crops = db.session.query(CropProfile).count()
        datasets = db.session.query(DatasetRegistry).count()
        climate = db.session.query(RegionalClimate).count()
        models = db.session.query(ModelRegistry).count()
        print(
            f"         regions={regions} cities={cities} crops={crops} "
            f"datasets={datasets} climate={climate} models={models}"
        )
        _assert(regions >= 6, f"Expected >=6 regions, got {regions}")
        _assert(cities >= 6, f"Expected >=6 cities, got {cities}")
        _assert(crops >= 30, f"Expected >=30 crops, got {crops}")
        _assert(datasets >= 8, f"Expected >=8 datasets, got {datasets}")
        _assert(climate >= 100000, f"Expected >=100000 climate rows, got {climate}")
        _assert(models >= 1, f"Expected >=1 ML model in registry, got {models}")

    check("Seeded reference & regional datasets present", _seed_counts)

    print("\n-- 2. Firebase Admin SDK Verification --")

    def _firebase_check():
        _assert(firebase_auth._firebase_app is not None, "Firebase app not initialized")
        _assert(
            firebase_auth._firebase_app.project_id == "mahsul-d3f9d",
            f"Unexpected project: {firebase_auth._firebase_app.project_id}",
        )

    check("Firebase Admin SDK initialized for mahsul-d3f9d", _firebase_check)

print("\n-- 3. HTTP Endpoints & Auth Enforcement --")
client = app.test_client()

check(
    "GET /health returns 200 ok",
    lambda: _assert(client.get("/health").status_code == 200),
)
check(
    "GET /api/v1/voice/status rejects unauthenticated (401)",
    lambda: _assert(client.get("/api/v1/voice/status").status_code == 401),
)
check(
    "POST /api/v1/voice/synthesize rejects unauthenticated (401)",
    lambda: _assert(client.post("/api/v1/voice/synthesize", json={"text": "hi"}).status_code == 401),
)
check(
    "POST /api/v1/media/transcribe rejects unauthenticated (401)",
    lambda: _assert(client.post("/api/v1/media/transcribe").status_code == 401),
)

print("\n-- 4. Authenticated Voice & Mascot Endpoints (Mocked Firebase Token) --")
FAKE_CLAIMS = {
    "uid": "smoke-test-uid-001",
    "email": "smoke@mahsul.local",
    "name": "Smoke Farmer",
    "email_verified": True,
}
AUTH_HDR = {"Authorization": "Bearer smoke-test-token"}

with patch("app.core.firebase_auth.verify_firebase_token", return_value=FAKE_CLAIMS):
    def _voice_status():
        resp = client.get("/api/v1/voice/status", headers=AUTH_HDR)
        _assert(resp.status_code == 200, f"Expected 200, got {resp.status_code}")
        data = resp.get_json()["data"]
        _assert(data["provider"] == "elevenlabs")
        _assert(data["stt_model"] == "scribe_v2")
        _assert(data["tts_model"] == "eleven_flash_v2_5")
        _assert(set(data["supported_languages"]) == {"en", "ar", "hi"})
        _assert("sk_" not in str(resp.get_json()), "API key leaked in /voice/status!")

    check("GET /api/v1/voice/status returns safe config (no key leak)", _voice_status)

    def _mascot_ar():
        resp = client.get("/api/v1/voice/mascot/scripts?language=ar", headers=AUTH_HDR)
        _assert(resp.status_code == 200, f"Expected 200, got {resp.status_code}")
        data = resp.get_json()["data"]
        _assert(data["language"] == "ar")
        _assert("welcome" in data["scripts"])
        _assert(len(data["scripts"]) >= 7)

    check("GET /api/v1/voice/mascot/scripts?language=ar returns 7+ Arabic scripts", _mascot_ar)

    def _mascot_hi():
        resp = client.get("/api/v1/voice/mascot/scripts?language=hi", headers=AUTH_HDR)
        _assert(resp.status_code == 200, f"Expected 200, got {resp.status_code}")
        data = resp.get_json()["data"]
        _assert(data["language"] == "hi")
        _assert("welcome" in data["scripts"])

    check("GET /api/v1/voice/mascot/scripts?language=hi returns Hindi scripts", _mascot_hi)

    def _synth_empty():
        resp = client.post("/api/v1/voice/synthesize", json={"text": "   ", "language": "en"}, headers=AUTH_HDR)
        _assert(resp.status_code == 400, f"Expected 400, got {resp.status_code}")
        _assert(resp.get_json()["error"]["code"] in ("bad_request", "empty_text"))

    check("POST /api/v1/voice/synthesize rejects empty text (400)", _synth_empty)

    def _transcribe_bad_ext():
        resp = client.post(
            "/api/v1/media/transcribe",
            data={"file": (io.BytesIO(b"\x00" * 500), "malware.exe")},
            content_type="multipart/form-data",
            headers=AUTH_HDR,
        )
        _assert(resp.status_code == 400, f"Expected 400, got {resp.status_code}")
        _assert(resp.get_json()["error"]["code"] == "unsupported_audio_format")

    check("POST /api/v1/media/transcribe rejects .exe upload (400)", _transcribe_bad_ext)

    def _transcribe_no_input():
        resp = client.post("/api/v1/media/transcribe", json={}, headers=AUTH_HDR)
        _assert(resp.status_code == 400, f"Expected 400, got {resp.status_code}")

    check("POST /api/v1/media/transcribe rejects missing file/media_id (400)", _transcribe_no_input)

with app.app_context():
    db.session.execute(
        text("DELETE FROM profiles WHERE firebase_uid = 'smoke-test-uid-001'")
    )
    db.session.commit()

passed = sum(1 for _, ok in results if ok)
total = len(results)
print(f"\n{'='*55}")
print(f"  {passed}/{total} end-to-end smoke tests passed")
print("=" * 55)
sys.exit(0 if passed == total else 1)
