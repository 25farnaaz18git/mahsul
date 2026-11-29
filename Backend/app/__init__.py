"""
maḥṣūl — Application factory
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

from flask import Flask, jsonify
from flask_cors import CORS

from app.config import settings


def create_app(config_override: dict | None = None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__, instance_relative_config=False)

    # --- Core config ---
    app.config["SECRET_KEY"] = settings.secret_key
    app.config["SQLALCHEMY_DATABASE_URI"] = settings.database_url
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["MAX_CONTENT_LENGTH"] = max(
        settings.max_csv_upload_mb,
        settings.max_image_upload_mb,
        settings.max_audio_upload_mb,
    ) * 1024 * 1024

    if config_override:
        app.config.update(config_override)

    # --- Logging ---
    logging.basicConfig(
        level=logging.DEBUG if settings.flask_env == "development" else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # --- CORS ---
    CORS(
        app,
        origins=settings.cors_origins,
        supports_credentials=True,
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Voice-Id", "X-Voice-Language", "X-Voice-Model", "X-Voice-Cache"],
        methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    )

    # --- Database ---
    from app.database.connection import init_db
    init_db(app)

    # --- Firebase Auth ---
    from app.core.firebase_auth import initialize_firebase
    initialize_firebase()

    # --- Blueprints ---
    _register_blueprints(app)

    # --- Health endpoints ---
    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "service": "mahsul-backend", "version": "1.0.0"})

    @app.get("/ready")
    def ready():
        try:
            from app.database.connection import db
            from sqlalchemy import text
            with db.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return jsonify({"status": "ready", "db": "ok"})
        except Exception as e:
            return jsonify({"status": "not_ready", "db": str(e)}), 503

    # --- Error handlers ---
    @app.errorhandler(400)
    def bad_request(e):
        return jsonify({"error": {"code": "bad_request", "message": str(e)}, "meta": {}}), 400

    @app.errorhandler(401)
    def unauthorized(e):
        return jsonify({"error": {"code": "unauthorized", "message": "Authentication required"}, "meta": {}}), 401

    @app.errorhandler(403)
    def forbidden(e):
        return jsonify({"error": {"code": "forbidden", "message": "Access denied"}, "meta": {}}), 403

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": {"code": "not_found", "message": "Resource not found"}, "meta": {}}), 404

    @app.errorhandler(422)
    def unprocessable(e):
        return jsonify({"error": {"code": "validation_error", "message": str(e)}, "meta": {}}), 422

    @app.errorhandler(429)
    def rate_limit(e):
        return jsonify({"error": {"code": "rate_limit_exceeded", "message": "Too many requests"}, "meta": {}}), 429

    @app.errorhandler(500)
    def internal_error(e):
        logging.getLogger(__name__).error("Internal server error", exc_info=True)
        return jsonify({"error": {"code": "internal_error", "message": "An internal error occurred"}, "meta": {}}), 500

    return app


def _register_blueprints(app: Flask) -> None:
    from app.api.auth import auth_bp
    from app.api.farms import farms_bp
    from app.api.observations import obs_bp
    from app.api.csv_imports import imports_bp
    from app.api.regions import regions_bp
    from app.api.weather import weather_bp
    from app.api.analytics import analytics_bp
    from app.api.predictions import predictions_bp
    from app.api.scenarios import scenarios_bp
    from app.api.recommendations import recs_bp
    from app.api.interventions import interventions_bp
    from app.api.chat import chat_bp
    from app.api.media import media_bp
    from app.api.voice import voice_bp
    from app.api.datasets import datasets_bp
    from app.api.models import models_bp

    prefix = "/api/v1"
    app.register_blueprint(auth_bp, url_prefix=prefix)
    app.register_blueprint(farms_bp, url_prefix=prefix)
    app.register_blueprint(obs_bp, url_prefix=prefix)
    app.register_blueprint(imports_bp, url_prefix=prefix)
    app.register_blueprint(regions_bp, url_prefix=prefix)
    app.register_blueprint(weather_bp, url_prefix=prefix)
    app.register_blueprint(analytics_bp, url_prefix=prefix)
    app.register_blueprint(predictions_bp, url_prefix=prefix)
    app.register_blueprint(scenarios_bp, url_prefix=prefix)
    app.register_blueprint(recs_bp, url_prefix=prefix)
    app.register_blueprint(interventions_bp, url_prefix=prefix)
    app.register_blueprint(chat_bp, url_prefix=prefix)
    app.register_blueprint(media_bp, url_prefix=prefix)
    app.register_blueprint(voice_bp, url_prefix=prefix)
    app.register_blueprint(datasets_bp, url_prefix=prefix)
    app.register_blueprint(models_bp, url_prefix=prefix)
