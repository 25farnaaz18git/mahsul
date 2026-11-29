"""
maḥṣūl — Optional CSV import & dataset export API
"""
from __future__ import annotations

import io
import uuid

from flask import Blueprint, g, jsonify, request, send_file

from app.core.firebase_auth import require_auth, require_farm_access
from app.database.connection import db
from app.database.models import CSVImportError, CSVImportJob
from app.services.auth_service import check_farm_access
from app.services.csv_service import (
    confirm_csv_import,
    export_observations_csv,
    generate_template,
    process_csv_upload,
)

imports_bp = Blueprint("imports", __name__)


def _r(data, status=200):
    return jsonify({"data": data, "meta": {"request_id": str(uuid.uuid4())}}), status


@imports_bp.post("/imports/csv")
@require_auth
@require_farm_access
def upload_csv():
    farm_id = request.form.get("farm_id")
    if "file" not in request.files:
        return jsonify({"error": {"code": "bad_request", "message": "No file provided"}, "meta": {}}), 400
    try:
        result = process_csv_upload(request.files["file"], farm_id, g.user.id, request.form.get("cycle_id"))
        return _r(result, 201)
    except ValueError as exc:
        return jsonify({"error": {"code": "validation_error", "message": str(exc)}, "meta": {}}), 422


@imports_bp.get("/imports/<job_id>/preview")
@require_auth
def get_preview(job_id: str):
    job = db.session.query(CSVImportJob).filter_by(id=job_id).first()
    if not job:
        return jsonify({"error": {"code": "not_found", "message": "Import job not found"}, "meta": {}}), 404
    if g.user.role != "administrator" and not check_farm_access(g.user.id, job.farm_id):
        return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403
    return _r({
        "job_id": job_id,
        "status": job.status,
        "row_count": job.row_count,
        "column_count": job.column_count,
        "column_mapping": job.column_mapping,
        "validation_summary": job.validation_summary,
    })


@imports_bp.patch("/imports/<job_id>/mapping")
@require_auth
def update_mapping(job_id: str):
    job = db.session.query(CSVImportJob).filter_by(id=job_id).first()
    if not job:
        return jsonify({"error": {"code": "not_found", "message": "Import job not found"}, "meta": {}}), 404
    if g.user.role != "administrator" and not check_farm_access(g.user.id, job.farm_id):
        return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403
    body = request.get_json(silent=True) or {}
    job.column_mapping = body.get("column_mapping", job.column_mapping)
    db.session.commit()
    return _r({"job_id": job_id, "column_mapping": job.column_mapping})


@imports_bp.post("/imports/<job_id>/confirm")
@require_auth
def confirm_import(job_id: str):
    job = db.session.query(CSVImportJob).filter_by(id=job_id).first()
    if not job:
        return jsonify({"error": {"code": "not_found", "message": "Import job not found"}, "meta": {}}), 404
    if g.user.role != "administrator" and not check_farm_access(g.user.id, job.farm_id):
        return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403
    result = confirm_csv_import(job)
    return _r(result)


@imports_bp.get("/imports/<job_id>/status")
@require_auth
def get_import_status(job_id: str):
    job = db.session.query(CSVImportJob).filter_by(id=job_id).first()
    if not job:
        return jsonify({"error": {"code": "not_found", "message": "Import job not found"}, "meta": {}}), 404
    if g.user.role != "administrator" and not check_farm_access(g.user.id, job.farm_id):
        return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403
    return _r({
        "job_id": job_id,
        "status": job.status,
        "imported_rows": job.imported_rows,
        "error_rows": job.error_rows,
    })


@imports_bp.get("/imports/<job_id>/errors")
@require_auth
def get_import_errors(job_id: str):
    job = db.session.query(CSVImportJob).filter_by(id=job_id).first()
    if not job:
        return jsonify({"error": {"code": "not_found", "message": "Import job not found"}, "meta": {}}), 404
    if g.user.role != "administrator" and not check_farm_access(g.user.id, job.farm_id):
        return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403
    errors = db.session.query(CSVImportError).filter_by(job_id=job_id).all()
    return _r([{"row": e.row_number, "column": e.column_name, "error": e.error_message, "raw": e.raw_value} for e in errors])


@imports_bp.get("/imports/template")
def get_template():
    csv_content = generate_template()
    return send_file(
        io.BytesIO(csv_content.encode("utf-8")),
        mimetype="text/csv",
        as_attachment=True,
        download_name="mahsul_observation_template.csv",
    )


@imports_bp.get("/farms/<farm_id>/datasets")
@require_auth
@require_farm_access
def list_farm_datasets(farm_id: str):
    jobs = db.session.query(CSVImportJob).filter_by(farm_id=farm_id, status="imported").all()
    return _r([{
        "id": j.id,
        "filename": j.original_filename,
        "rows": j.imported_rows,
        "created_at": j.created_at.isoformat(),
    } for j in jobs])


@imports_bp.get("/farms/<farm_id>/datasets/export")
@require_auth
@require_farm_access
def export_farm_dataset(farm_id: str):
    csv_data = export_observations_csv(farm_id, request.args.get("cycle_id"))
    return send_file(
        io.BytesIO(csv_data.encode("utf-8")),
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"mahsul_farm_{farm_id[:8]}_export.csv",
    )
