"""
mahsul - Voice service unit tests (no network required).
Run with: .venv\Scripts\python.exe scripts\run_voice_unit_tests.py
"""
from __future__ import annotations
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.voice_service import (
    VoiceServiceError,
    check_rate_limit,
    normalize_language,
    prepare_text_for_speech,
    validate_audio_upload,
)
from app.services import voice_service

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


print("\n-- 1. Language Normalization --")
check("normalize ar-SA -> ar", lambda: _assert(normalize_language("ar-SA") == "ar"))
check("normalize hi-IN -> hi", lambda: _assert(normalize_language("hi-IN") == "hi"))
check("normalize en-US -> en", lambda: _assert(normalize_language("en-US") == "en"))
check("normalize 'auto' -> auto", lambda: _assert(normalize_language("auto") == "auto"))
check("normalize None -> auto", lambda: _assert(normalize_language(None) == "auto"))



print("\n-- 2. Markdown -> Speech Text --")


def _md_test():
    text = "**Health Score:** 85/100\n- EC: 1.5 mS/cm\n- pH: 6.2"
    out = prepare_text_for_speech(text)
    _assert("**" not in out, "bold markdown survived")
    _assert("1.5 mS/cm" in out, "unit mS/cm was stripped")
    _assert("6.2" in out, "pH value was stripped")


check("strips bold markdown, preserves units", _md_test)


print("\n-- 3. Audio Validation --")


def _valid():
    validate_audio_upload(b"\x00" * 500, "test.webm", "audio/webm")


check("accepts valid webm", _valid)


def _bad_ext():
    try:
        validate_audio_upload(b"\x00" * 500, "evil.exe", "application/x-msdownload")
        raise AssertionError("Should have raised VoiceServiceError")
    except VoiceServiceError as e:
        _assert(e.code == "unsupported_audio_format", f"wrong code: {e.code}")


check("rejects .exe extension", _bad_ext)


def _too_small():
    try:
        validate_audio_upload(b"\x00" * 50, "tiny.webm", "audio/webm")
        raise AssertionError("Should have raised VoiceServiceError")
    except VoiceServiceError as e:
        _assert(e.code == "invalid_audio", f"wrong code: {e.code}")


check("rejects tiny/empty audio", _too_small)


def _too_long():
    try:
        validate_audio_upload(b"\x00" * 500, "clip.webm", "audio/webm", duration_sec=90)
        raise AssertionError("Should have raised VoiceServiceError")
    except VoiceServiceError as e:
        _assert(e.code == "audio_too_long", f"wrong code: {e.code}")


check("rejects >60s duration", _too_long)


print("\n-- 4. Rate Limiter --")


def _first_request():
    check_rate_limit("test-first-" + str(time.monotonic()))


check("accepts first request", _first_request)


def _exhaust():
    uid = "exhaust-" + str(id({}))
    voice_service._USER_REQUEST_TIMESTAMPS[uid] = [time.monotonic()] * 20
    try:
        check_rate_limit(uid)
        raise AssertionError("Should have raised VoiceServiceError")
    except VoiceServiceError as e:
        _assert(e.code == "rate_limit_exceeded", f"wrong code: {e.code}")
    finally:
        voice_service._USER_REQUEST_TIMESTAMPS.pop(uid, None)


check("rejects when limit exhausted (20 req/60s)", _exhaust)


print("\n-- 5. TTS Input Validation (no network) --")
from app.services.voice_service import synthesize_speech


def _empty_text():
    try:
        synthesize_speech("", language="en")
        raise AssertionError("Should have raised VoiceServiceError")
    except VoiceServiceError as e:
        _assert(e.code == "empty_text", f"wrong code: {e.code}")


check("TTS rejects empty text", _empty_text)


def _too_long_text():
    try:
        synthesize_speech("x" * 1500, language="en")
        raise AssertionError("Should have raised VoiceServiceError")
    except VoiceServiceError as e:
        _assert(e.code == "text_too_long", f"wrong code: {e.code}")


check("TTS rejects text > 1200 chars", _too_long_text)


# Summary
passed = sum(1 for _, ok in results if ok)
total = len(results)
print(f"\n{'='*50}")
print(f"  {passed}/{total} unit tests passed")
if passed == total:
    print("  ALL PASS")
else:
    print("  FAILURES:")
    for label, ok in results:
        if not ok:
            print(f"    - {label}")
print("=" * 50)
sys.exit(0 if passed == total else 1)
