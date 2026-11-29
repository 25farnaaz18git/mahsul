"""
maḥṣūl — Dataset registry API (public metadata)
"""
from __future__ import annotations

import uuid

from flask import Blueprint, jsonify

from app.database.connection import db
from app.database.models import DatasetRegistry

datasets_bp = Blueprint("datasets", __name__)


@datasets_bp.get("/datasets")
def list_datasets():
    datasets = db.session.query(DatasetRegistry).order_by(DatasetRegistry.dataset_id).all()
    return jsonify({
        "data": [{
            "dataset_id": d.dataset_id,
            "name": d.name,
            "source_url": d.source_url,
            "doi": d.doi,
            "license": d.license,
            "version": d.version,
            "row_count": d.row_count,
            "column_count": d.column_count,
            "processing_status": d.processing_status,
            "geographical_coverage": d.geographical_coverage,
            "temporal_coverage": d.temporal_coverage,
            "known_limitations": d.known_limitations,
        } for d in datasets],
        "meta": {"request_id": str(uuid.uuid4())},
    })
