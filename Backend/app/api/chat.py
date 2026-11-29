"""
maḥṣūl — Chat / Conversational intelligence API (AgriCopilot)
Integrates RAG retrieval, Gemini multi-key manager, structured response formatting.
"""
from __future__ import annotations

import uuid

from flask import Blueprint, g, jsonify, request

from app.core.firebase_auth import require_auth, require_farm_access
from app.database.connection import db
from app.database.models import AnalysisRun, ChatMessage, ChatSession, CropCycle, Farm, ObservationDraft
from app.services.ai_service import extract_observations_from_text, generate_copilot_reply
from app.services.auth_service import check_farm_access

chat_bp = Blueprint("chat", __name__)


def _r(data, status=200):
    return jsonify({"data": data, "meta": {"request_id": str(uuid.uuid4())}}), status


@chat_bp.post("/chat/sessions")
@require_auth
@require_farm_access
def create_session():
    body = request.get_json(silent=True) or {}
    farm_id = body.get("farm_id")
    session = ChatSession(
        farm_id=farm_id,
        user_id=g.user.id,
        cycle_id=body.get("cycle_id"),
        language=body.get("locale", "en"),
    )
    db.session.add(session)
    db.session.commit()
    return _r({"session_id": session.id, "language": session.language}, 201)


@chat_bp.post("/chat/messages")
@require_auth
def send_message():
    body = request.get_json(silent=True) or {}
    session_id = body.get("session_id")
    text = (body.get("text") or "").strip()
    locale = body.get("locale") or body.get("language") or "en"
    voice_mode = bool(body.get("voice_mode", False))

    if not session_id:
        return jsonify({"error": {"code": "bad_request", "message": "session_id required"}, "meta": {}}), 400

    session = db.session.query(ChatSession).filter_by(id=session_id).first()
    if not session:
        return jsonify({"error": {"code": "not_found", "message": "Session not found"}, "meta": {}}), 404

    if g.user.role != "administrator" and not check_farm_access(g.user.id, session.farm_id):
        return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403

    user_msg = ChatMessage(
        session_id=session_id,
        farm_id=session.farm_id,
        actor="user",
        language=locale,
        content=text,
        attachment_ids=body.get("media_ids"),
    )
    db.session.add(user_msg)
    db.session.flush()

    farm = db.session.query(Farm).filter_by(id=session.farm_id).first()
    cycle = db.session.query(CropCycle).filter_by(id=session.cycle_id).first() if session.cycle_id else None

    farm_context = {
        "crop": cycle.crop if cycle else "unknown",
        "system_type": farm.system_type if farm else "hydroponics",
        "city": farm.city if farm else "unknown",
        "country": farm.country if farm else "SA",
    }

    latest_run = (
        db.session.query(AnalysisRun)
        .filter_by(farm_id=session.farm_id)
        .order_by(AnalysisRun.created_at.desc())
        .first()
    )
    history_rows = (
        db.session.query(ChatMessage)
        .filter_by(session_id=session_id)
        .order_by(ChatMessage.created_at.desc())
        .limit(6)
        .all()
    )
    history = [{"actor": m.actor, "content": m.content} for m in reversed(history_rows)]

    extraction = {}
    draft_id = None
    if text:
        extraction = extract_observations_from_text(text, farm_context, locale)
        if extraction.get("observations") or extraction.get("resource_events"):
            draft = ObservationDraft(
                farm_id=session.farm_id,
                cycle_id=session.cycle_id,
                raw_message_id=user_msg.id,
                extraction_json=extraction,
                review_state="pending",
                idempotency_key=str(uuid.uuid4()),
            )
            db.session.add(draft)
            db.session.flush()
            draft_id = draft.id

    # Generate AgriCopilot response
    if draft_id and extraction.get("next_question"):
        # Measurement extraction succeeded; ask a clarifying question first
        copilot_result = {
            "message": extraction["next_question"],
            "summary": extraction["next_question"],
            "recommended_actions": [],
            "sources": [],
            "limitations": [],
            "language": locale,
            "speech_text": extraction["next_question"],
            "response_mode": "extraction",
        }
    elif text:
        copilot_result = generate_copilot_reply(
            user_text=text,
            farm_context=farm_context,
            analytics_snapshot=latest_run.results_json if latest_run else None,
            history=history,
            language=locale,
            user_role=g.user.role,
            user_id=g.user.id,
            farm_id=session.farm_id,
        )
    else:
        copilot_result = {
            "message": "What measurements or observations would you like to record today?",
            "summary": "",
            "recommended_actions": [],
            "sources": [],
            "limitations": [],
            "language": locale,
            "speech_text": "What measurements or observations would you like to record today?",
            "response_mode": "local_fallback",
        }

    assistant_msg = ChatMessage(
        session_id=session_id,
        farm_id=session.farm_id,
        actor="assistant",
        language=locale,
        content=copilot_result["message"],
        draft_id=draft_id,
    )
    db.session.add(assistant_msg)
    db.session.commit()

    resp_payload = {
        "message_id": assistant_msg.id,
        "response": copilot_result["message"],
        "summary": copilot_result.get("summary", ""),
        "recommended_actions": copilot_result.get("recommended_actions", []),
        "sources": copilot_result.get("sources", []),
        "limitations": copilot_result.get("limitations", []),
        "language": copilot_result.get("language", locale),
        "speech_text": copilot_result.get("speech_text", ""),
        "response_mode": copilot_result.get("response_mode", "local_fallback"),
        "draft_id": draft_id,
        "extraction": extraction if draft_id else None,
        "requires_confirmation": draft_id is not None,
    }
    if voice_mode:
        resp_payload["voice_synthesis"] = {
            "ready": True,
            "endpoint": "/api/v1/voice/synthesize",
            "language": locale,
            "message_id": assistant_msg.id,
        }
    return _r(resp_payload)
