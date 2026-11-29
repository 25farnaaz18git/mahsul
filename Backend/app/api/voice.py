"""
maḥṣūl — ElevenLabs Voice Synthesis & Mascot Narration API
"""
from __future__ import annotations

import uuid

from flask import Blueprint, Response, g, jsonify, request, stream_with_context

from app.config import settings
from app.core.firebase_auth import require_auth
from app.database.connection import db
from app.database.models import ChatMessage
from app.services.auth_service import check_farm_access
from app.services.voice_service import (
    MASCOT_SCRIPTS,
    VoiceServiceError,
    check_rate_limit,
    normalize_language,
    synthesize_speech,
)

voice_bp = Blueprint("voice", __name__)


@voice_bp.get("/voice/status")
@require_auth
def voice_status():
    """Return safe Voice AI configuration and supported languages (never exposes API keys)."""
    return jsonify({
        "data": {
            "voice_enabled": bool(settings.voice_enabled and settings.elevenlabs_api_key),
            "provider": settings.voice_provider,
            "stt_model": settings.elevenlabs_stt_model,
            "tts_model": settings.elevenlabs_tts_model,
            "supported_languages": ["en", "ar", "hi"],
            "max_audio_duration_sec": settings.max_audio_duration_sec,
            "max_tts_chars": settings.max_tts_chars,
            "voices": {
                "ar": settings.elevenlabs_voice_id_ar,
                "hi": settings.elevenlabs_voice_id_hi,
                "en": settings.elevenlabs_voice_id_en,
            },
        },
        "meta": {"request_id": str(uuid.uuid4())},
    })


@voice_bp.get("/voice/mascot/scripts")
@require_auth
def list_mascot_scripts():
    """Return approved role-aware product tour narration scripts in en/ar/hi."""
    lang = normalize_language(request.args.get("language") or "en")
    if lang == "auto":
        lang = "en"
    scripts = {
        key: {
            "key": key,
            "language": lang,
            "text": variants.get(lang, variants["en"]),
            "available_languages": list(variants.keys()),
        }
        for key, variants in MASCOT_SCRIPTS.items()
    }
    return jsonify({
        "data": {
            "role": g.user.role,
            "language": lang,
            "scripts": scripts,
        },
        "meta": {"request_id": str(uuid.uuid4())},
    })


@voice_bp.post("/voice/synthesize")
@require_auth
def synthesize():
    """
    Generate natural MP3 speech from an authorized AgriCopilot response
    or approved farmer mascot narration.
    """
    body = request.get_json(silent=True) or {}
    language = normalize_language(body.get("language") or body.get("locale") or "en")
    if language == "auto":
        language = "en"

    stream = bool(body.get("stream", False))
    cacheable = bool(body.get("cacheable", False))
    mascot_key = body.get("mascot_key")
    farm_id = body.get("farm_id")
    message_id = body.get("message_id")
    text = (body.get("text") or "").strip()

    if farm_id and g.user.role != "administrator" and not check_farm_access(g.user.id, farm_id):
        return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403

    if message_id:
        msg = db.session.query(ChatMessage).filter_by(id=message_id).first()
        if not msg:
            return jsonify({"error": {"code": "not_found", "message": "Message not found"}, "meta": {}}), 404
        if g.user.role != "administrator" and not check_farm_access(g.user.id, msg.farm_id):
            return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403
        if not text:
            text = msg.content or ""

    if mascot_key:
        script_map = MASCOT_SCRIPTS.get(mascot_key)
        if not script_map:
            return jsonify({"error": {"code": "not_found", "message": f"Unknown mascot_key '{mascot_key}'"}, "meta": {}}), 404
        text = script_map.get(language, script_map["en"])
        cacheable = True

    if not text:
        return jsonify({"error": {"code": "bad_request", "message": "Provide 'text', 'message_id', or 'mascot_key'."}, "meta": {}}), 400

    try:
        check_rate_limit(g.user.id)
        audio_or_iter, meta = synthesize_speech(
            text=text,
            language=language,
            stream=stream,
            cacheable=cacheable,
        )
    except VoiceServiceError as exc:
        return jsonify({"error": {"code": exc.code, "message": exc.message}, "meta": {}}), exc.status_code

    headers = {
        "X-Voice-Id": meta["voice_id"],
        "X-Voice-Language": meta["language"],
        "X-Voice-Model": meta["model_id"],
        "X-Voice-Cache": "hit" if meta["cached"] else "miss",
        "Cache-Control": "no-store" if not cacheable else "private, max-age=86400",
    }

    if stream and not isinstance(audio_or_iter, (bytes, bytearray)):
        return Response(
            stream_with_context(audio_or_iter),
            mimetype="audio/mpeg",
            headers=headers,
        )

    return Response(audio_or_iter, mimetype="audio/mpeg", headers=headers)
