"""
maḥṣūl — Storage service (local protected files, cloud-ready adapter)
"""
from __future__ import annotations
import hashlib, logging, os, uuid
from pathlib import Path
from typing import Optional
from werkzeug.datastructures import FileStorage
from app.config import settings

logger = logging.getLogger(__name__)

ALLOWED_IMAGE = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_AUDIO = {"audio/webm", "audio/mp4", "audio/mpeg", "audio/ogg", "audio/wav", "audio/x-wav"}
ALLOWED_CSV   = {"text/csv", "text/plain", "application/csv", "application/vnd.ms-excel",
                 "application/octet-stream"}

class StorageError(Exception):
    pass

def _subdir(kind: str) -> str:
    return {"crop_photo": "images", "meter_photo": "images",
            "voice_recording": "audio", "csv_upload": "csv"}.get(kind, "temp")

def save_file(file: FileStorage, farm_id: str, kind: str, max_mb: Optional[int] = None) -> dict:
    if not file or not file.filename:
        raise StorageError("No file provided")
    mime = file.mimetype or ""
    allowed = {"crop_photo": ALLOWED_IMAGE, "meter_photo": ALLOWED_IMAGE,
                "voice_recording": ALLOWED_AUDIO, "csv_upload": ALLOWED_CSV}.get(kind, ALLOWED_IMAGE | ALLOWED_AUDIO | ALLOWED_CSV)
    if mime and mime not in allowed:
        raise StorageError(f"File type '{mime}' not allowed for '{kind}'")
    content = file.read()
    file.seek(0)
    max_bytes = (max_mb or settings.max_image_upload_mb) * 1024 * 1024
    if len(content) > max_bytes:
        raise StorageError(f"File exceeds {max_mb}MB limit")
    ext = Path(file.filename).suffix.lower()
    if not ext or len(ext) > 10:
        ext = ""
    storage_filename = f"{uuid.uuid4().hex}{ext}"
    sha256 = hashlib.sha256(content).hexdigest()
    upload_dir = settings.upload_path / _subdir(kind) / farm_id
    upload_dir.mkdir(parents=True, exist_ok=True)
    private_path = upload_dir / storage_filename
    with open(private_path, "wb") as f:
        f.write(content)
    return {
        "storage_filename": storage_filename,
        "private_path": str(private_path),
        "mime_type": mime,
        "size_bytes": len(content),
        "sha256": sha256,
    }

def get_file_path(private_path: str, farm_id: str, user_farm_ids: list[str]) -> Optional[Path]:
    if farm_id not in user_farm_ids:
        return None
    path = Path(private_path)
    try:
        path.resolve().relative_to(settings.upload_path.resolve())
    except ValueError:
        logger.warning("Path traversal attempt: %s", private_path)
        return None
    return path if path.exists() else None

def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
