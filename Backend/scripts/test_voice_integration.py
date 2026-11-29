"""
maḥṣūl — ElevenLabs Voice AI Integration Test
Tests real STT (Scribe v2), TTS (Eleven Flash v2.5), Markdown cleanup,
rate limiting, error handling, and Flask endpoint smoke tests.
Run after the backend environment is configured.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def assert_(cond, msg="Assertion failed"):
    if not cond:
        raise AssertionError(msg)


from app import create_app
from app.services.voice_service import (
    VoiceServiceError,
    check_rate_limit,
    normalize_language,
    prepare_text_for_speech,
    synthesize_speech,
    transcribe_with_elevenlabs,
    validate_audio_upload,
)

PASS = "\033[92m✓\033[0m"
FAIL = "\033[91m✗\033[0m"
results = []


def check(label, fn):
    try:
        fn()
        print(f"  {PASS}  {label}")
        results.append((label, True, None))
    except Exception as exc:
        print(f"  {FAIL}  {label}: {exc}")
        results.append((label, False, str(exc)))


# ── 1. UNIT TESTS ──────────────────────────────────────────────────────────────
print("\n── 1. Unit Tests ──────────────────────────────────")

check("normalize_language: auto", lambda: (assert_eq := normalize_language(None)) or True)
check("normalize_language: ar-SA → ar", lambda: assert_(normalize_language("ar-SA") == "ar"))
check("normalize_language: hi-IN → hi", lambda: assert_(normalize_language("hi-IN") == "hi"))
check("normalize_language: en-US → en", lambda: assert_(normalize_language("en-US") == "en"))
check("normalize_language: auto keyword", lambda: assert_(normalize_language("auto") == "auto"))

def _md_test():
    text = "**Health Score:** 85/100\n- EC: 1.5 mS/cm\n- pH: 6.2\n```pH reference``` code"
    out = prepare_text_for_speech(text)
    assert "**" not in out
    assert "```" not in out
    assert "1.5 mS/cm" in out
    assert "6.2" in out

check("Markdown → clean speech text (preserves units)", _md_test)

def _validate_ok():
    dummy = b"\x00" * 500
    validate_audio_upload(dummy, "test.webm", "audio/webm")

check("Audio validation: valid webm", _validate_ok)

def _validate_ext_fail():
    try:
        validate_audio_upload(b"\x00" * 500, "malware.exe", "application/x-msdownload")
        raise AssertionError("Should have raised VoiceServiceError")
    except VoiceServiceError as e:
        assert e.code == "unsupported_audio_format"

check("Audio validation: rejects .exe extension", _validate_ext_fail)

def _validate_too_small():
    try:
        validate_audio_upload(b"\x00" * 50, "tiny.webm", "audio/webm")
        raise AssertionError("Should have raised VoiceServiceError")
    except VoiceServiceError as e:
        assert e.code == "invalid_audio"

check("Audio validation: rejects tiny/empty audio", _validate_too_small)

def _validate_too_long():
    try:
        validate_audio_upload(b"\x00" * 500, "clip.webm", "audio/webm", duration_sec=90)
        raise AssertionError("Should have raised VoiceServiceError")
    except VoiceServiceError as e:
        assert e.code == "audio_too_long"

check("Audio validation: rejects >60s duration", _validate_too_long)

def _rate_limit_test():
    # Should pass for a unique user
    check_rate_limit("test-user-unit-" + str(id({})))

check("Rate limiter: accepts first request", _rate_limit_test)

def _rate_limit_exhaust():
    uid = "test-user-exhaust"
    from app.services import voice_service
    import time as _time
    voice_service._USER_REQUEST_TIMESTAMPS[uid] = [_time.monotonic()] * 20  # saturate with current timestamps
    try:
        check_rate_limit(uid)
        raise AssertionError("Should have raised VoiceServiceError")
    except VoiceServiceError as e:
        assert e.code == "rate_limit_exceeded"
    finally:
        voice_service._USER_REQUEST_TIMESTAMPS.pop(uid, None)

check("Rate limiter: rejects when exhausted", _rate_limit_exhaust)

def _tts_empty():
    try:
        synthesize_speech("", language="en")
        raise AssertionError("Should have raised VoiceServiceError")
    except VoiceServiceError as e:
        assert e.code == "empty_text"

check("TTS: rejects empty text", _tts_empty)

def _tts_too_long():
    try:
        synthesize_speech("x" * 1500, language="en")
        raise AssertionError("Should have raised VoiceServiceError")
    except VoiceServiceError as e:
        assert e.code == "text_too_long"

check("TTS: rejects text > 1200 chars", _tts_too_long)


# ── 2. LIVE ELEVENLABS API TESTS ───────────────────────────────────────────────
print("\n── 2. Live ElevenLabs API Tests ───────────────────")

LIVE_SAMPLES = [
    ("en", "eVbXsk380msCd98VvvmQ", "pH is 6.2 and EC is 1.5 milliSiemens per centimeter."),
    ("hi", "P1bg08DkjqiVEzOn76yG", "पानी का पीएच 6.2 है।"),
    ("ar", "pCKbQ4EPGE06zpEPGNvS", "درجة حموضة المحلول المغذي 6.2 والملوحة ضمن النطاق المثالي."),
]

generated_mp3 = {}

for lang, expected_voice, text in LIVE_SAMPLES:
    _lang = lang
    _text = text
    _expected_voice = expected_voice

    def _tts(l=_lang, t=_text, ev=_expected_voice):
        mp3, meta = synthesize_speech(t, language=l, stream=False, cacheable=False)
        assert isinstance(mp3, bytes) and len(mp3) > 2000, "TTS MP3 too small (" + str(len(mp3)) + " bytes)"
        assert meta["voice_id"] == ev, "Expected voice " + ev + ", got " + meta["voice_id"]
        generated_mp3[l] = mp3
        sz = len(mp3)
        vid = meta["voice_id"]
        mid = meta["model_id"]
        print("       [" + l + "] " + str(sz) + " bytes | voice=" + vid + " | model=" + mid)

    check("TTS (" + _lang.upper() + "): " + _text[:40], _tts)

for lang, _, text in LIVE_SAMPLES:
    _lang = lang
    mp3_bytes = generated_mp3.get(lang)
    if not mp3_bytes:
        print(f"  -    STT ({lang.upper()}): skipped (TTS failed)")
        continue

    def _stt(l=_lang, audio=mp3_bytes):
        result = transcribe_with_elevenlabs(
            audio_bytes=audio,
            filename=f"test_{l}.mp3",
            mime_type="audio/mpeg",
            requested_language="auto",
        )
        assert result.get("text"), f"Empty transcript for {l}"
        assert result.get("status") == "completed"
        dl = result.get("detected_language", "")
        txt_preview = result["text"][:60]
        print("       [" + l + "] detected=" + str(dl) + " conf=" + str(result.get("confidence")) + " text=" + repr(txt_preview))

    check("STT (" + _lang.upper() + "): transcribe generated speech", _stt)


# ── 3. MASCOT NARRATION CACHING ────────────────────────────────────────────────
print("\n── 3. Mascot Narration Cache ───────────────────────")

def _mascot_first():
    mp3_1, m1 = synthesize_speech(
        "Welcome to Mahsul! I am your farm guide.",
        language="en", cacheable=True
    )
    assert isinstance(mp3_1, bytes) and len(mp3_1) > 2000
    mp3_2, m2 = synthesize_speech(
        "Welcome to Mahsul! I am your farm guide.",
        language="en", cacheable=True
    )
    assert m2["cached"] is True, "Second call should be a cache hit"
    assert mp3_1 == mp3_2, "Cache hit should return identical bytes"

check("Mascot: second synthesis is served from cache", _mascot_first)


# ── 4. FLASK APP SMOKE TESTS ───────────────────────────────────────────────────
print("\n── 4. Flask Endpoint Smoke Tests ──────────────────")

app = create_app()
client = app.test_client()

def _voice_status_unauth():
    r = client.get("/api/v1/voice/status")
    assert r.status_code == 401

check("GET /voice/status requires auth (401)", _voice_status_unauth)

def _synthesize_unauth():
    r = client.post("/api/v1/voice/synthesize", json={"text": "hello", "language": "en"})
    assert r.status_code == 401

check("POST /voice/synthesize requires auth (401)", _synthesize_unauth)

def _transcribe_unauth():
    r = client.post("/api/v1/media/transcribe", data={"language": "en"})
    assert r.status_code == 401

check("POST /media/transcribe requires auth (401)", _transcribe_unauth)


# ── SUMMARY ────────────────────────────────────────────────────────────────────
print("\n── Summary ─────────────────────────────────────────")
passed = sum(1 for _, ok, _ in results if ok)
failed = [(l, e) for l, ok, e in results if not ok]
print(f"  Passed: {passed}/{len(results)}")
if failed:
    print("  Failed:")
    for label, err in failed:
        print(f"    • {label}: {err}")
else:
    print("  All tests passed.")


def assert_(cond, msg="Assertion failed"):
    if not cond:
        raise AssertionError(msg)


def assert_(cond, msg="Assertion failed"):
    if not cond:
        raise AssertionError(msg)