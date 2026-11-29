"""
maḥṣūl — Media upload, retrieval, transcription, and image analysis API
"""
from __future__ import annotations

import uuid

from flask import Blueprint, g, jsonify, request, send_file

from app.config import settings
from app.core.firebase_auth import require_auth
from app.database.connection import db
from app.database.models import Farm, FarmMember, MediaAsset
from app.services.ai_service import analyze_crop_image, analyze_meter_image
from app.services.auth_service import check_farm_access
from app.services.storage_service import get_file_path, save_file
from app.services.voice_service import VoiceServiceError, check_rate_limit, transcribe_with_elevenlabs

media_bp = Blueprint("media", __name__)


@media_bp.post("/media/upload")
@require_auth
def upload_media():
    farm_id = request.form.get("farm_id")
    raw_kind = (request.form.get("kind") or "other").strip().lower()
    kind = {"crop": "crop_photo", "meter": "meter_photo"}.get(raw_kind, raw_kind)
    if kind not in {"crop_photo", "meter_photo", "voice_recording", "csv_upload", "other"}:
        kind = "other"

    if not farm_id:
        return jsonify({"error": {"code": "bad_request", "message": "farm_id required"}, "meta": {}}), 400
    if g.user.role != "administrator" and not check_farm_access(g.user.id, farm_id):
        return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403
    if "file" not in request.files:
        return jsonify({"error": {"code": "bad_request", "message": "No file uploaded"}, "meta": {}}), 400

    file = request.files["file"]
    max_mb = settings.max_image_upload_mb
    if kind == "voice_recording":
        max_mb = settings.max_audio_upload_mb
    elif kind == "csv_upload":
        max_mb = settings.max_csv_upload_mb

    try:
        saved = save_file(file, farm_id, kind, max_mb)
    except Exception as exc:
        return jsonify({"error": {"code": "upload_failed", "message": str(exc)}, "meta": {}}), 400

    asset = MediaAsset(
        farm_id=farm_id,
        uploader_id=g.user.id,
        private_path=saved["private_path"],
        storage_filename=saved["storage_filename"],
        mime_type=saved["mime_type"],
        size_bytes=saved["size_bytes"],
        sha256=saved["sha256"],
        kind=kind,
    )
    db.session.add(asset)
    db.session.commit()

    return jsonify({
        "data": {"media_id": asset.id, "kind": kind},
        "meta": {"request_id": str(uuid.uuid4())},
    }), 201


@media_bp.get("/media/<media_id>")
@require_auth
def get_media(media_id: str):
    asset = db.session.query(MediaAsset).filter_by(id=media_id, is_deleted=False).first()
    if not asset:
        return jsonify({"error": {"code": "not_found", "message": "Media not found"}, "meta": {}}), 404
    if g.user.role != "administrator" and not check_farm_access(g.user.id, asset.farm_id):
        return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403

    memberships = db.session.query(FarmMember).filter_by(user_id=g.user.id).all()
    user_farm_ids = [m.farm_id for m in memberships]
    if g.user.role == "administrator":
        user_farm_ids.append(asset.farm_id)

    path = get_file_path(asset.private_path, asset.farm_id, user_farm_ids)
    if not path:
        return jsonify({"error": {"code": "not_found", "message": "File not found"}, "meta": {}}), 404

    return send_file(path, mimetype=asset.mime_type)


@media_bp.post("/media/transcribe")
@require_auth
def transcribe():
    """
    Transcribe farmer voice recording using ElevenLabs Scribe.
    Supports direct multipart/form-data ('file') without storing raw audio,
    or JSON {'media_id'} for an existing authorized MediaAsset.
    """
    try:
        check_rate_limit(g.user.id)

        if "file" in request.files:
            file = request.files["file"]
            farm_id = request.form.get("farm_id")
            if farm_id and g.user.role != "administrator" and not check_farm_access(g.user.id, farm_id):
                return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403

            req_lang = request.form.get("language") or request.form.get("locale") or "auto"
            dur_raw = request.form.get("duration_sec")
            duration_sec = float(dur_raw) if dur_raw else None

            audio_bytes = file.read()
            result = transcribe_with_elevenlabs(
                audio_bytes=audio_bytes,
                filename=file.filename or "recording.webm",
                mime_type=file.mimetype,
                requested_language=req_lang,
                duration_sec=duration_sec,
            )
            return jsonify({"data": result, "meta": {"request_id": str(uuid.uuid4())}})

        body = request.get_json(silent=True) or {}
        media_id = body.get("media_id")
        if not media_id:
            return jsonify({"error": {"code": "bad_request", "message": "Multipart 'file' or JSON 'media_id' required"}, "meta": {}}), 400

        req_lang = body.get("language") or body.get("locale") or "auto"
        asset = db.session.query(MediaAsset).filter_by(id=media_id, is_deleted=False).first()
        if not asset:
            return jsonify({"error": {"code": "not_found", "message": "Media not found"}, "meta": {}}), 404
        if g.user.role != "administrator" and not check_farm_access(g.user.id, asset.farm_id):
            return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403

        with open(asset.private_path, "rb") as f:
            audio_bytes = f.read()

        result = transcribe_with_elevenlabs(
            audio_bytes=audio_bytes,
            filename=asset.storage_filename or "recording.webm",
            mime_type=asset.mime_type,
            requested_language=req_lang,
        )
        return jsonify({"data": result, "meta": {"request_id": str(uuid.uuid4())}})
    except VoiceServiceError as exc:
        return jsonify({"error": {"code": exc.code, "message": exc.message}, "meta": {}}), exc.status_code


@media_bp.post("/media/analyze")
@require_auth
def analyze_media():
    body = request.get_json(silent=True) or {}
    media_id = body.get("media_id")
    kind = body.get("kind", "crop")

    asset = db.session.query(MediaAsset).filter_by(id=media_id, is_deleted=False).first()
    if not asset:
        return jsonify({"error": {"code": "not_found", "message": "Media not found"}, "meta": {}}), 404
    if g.user.role != "administrator" and not check_farm_access(g.user.id, asset.farm_id):
        return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403

    with open(asset.private_path, "rb") as f:
        image_bytes = f.read()

    farm = db.session.query(Farm).filter_by(id=asset.farm_id).first()
    farm_context = {"system_type": farm.system_type if farm else "hydroponics"}

    if kind == "meter":
        result = analyze_meter_image(image_bytes, asset.mime_type)
    else:
        result = analyze_crop_image(image_bytes, asset.mime_type, farm_context)

    return jsonify({"data": result, "meta": {"request_id": str(uuid.uuid4())}})
