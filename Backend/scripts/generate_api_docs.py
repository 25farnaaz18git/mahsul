"""
maḥṣūl — Generate OpenAPI 3.0 Specification & Postman Collection from Flask routes
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app import create_app

DOCS_DIR = BASE_DIR / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)


def generate_openapi_and_postman():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})

    paths = {}
    postman_items = []

    for rule in sorted(app.url_map.iter_rules(), key=lambda r: r.rule):
        if rule.rule.startswith("/static"):
            continue
        oa_path = rule.rule.replace("<", "{").replace(">", "}")
        methods = [m for m in sorted(rule.methods) if m not in ("HEAD", "OPTIONS")]
        if not methods:
            continue

        paths.setdefault(oa_path, {})
        for method in methods:
            is_public = oa_path in ("/health", "/ready", "/api/v1/crop-profiles", "/api/v1/datasets", "/api/v1/models", "/api/v1/imports/template") or oa_path.startswith("/api/v1/regions") or oa_path.startswith("/api/v1/atlas") or oa_path.startswith("/api/v1/climate") or oa_path.startswith("/api/v1/crops")
            op = {
                "summary": f"{method} {oa_path}",
                "operationId": f"{method.lower()}_{rule.endpoint.replace('.', '_')}",
                "responses": {
                    "200": {"description": "Successful response (`{data, meta}` envelope)"},
                    "401": {"description": "Unauthorized (missing or invalid Firebase ID token)"},
                    "403": {"description": "Forbidden (cross-farm or role access denied)"},
                    "422": {"description": "Validation error"},
                },
            }
            if not is_public:
                op["security"] = [{"FirebaseBearerAuth": []}]
            paths[oa_path][method.lower()] = op

            # Postman item
            pm_url = "{{base_url}}" + oa_path
            pm_item = {
                "name": f"{method} {oa_path}",
                "request": {
                    "method": method,
                    "header": (
                        [{"key": "Authorization", "value": "Bearer {{firebase_id_token}}", "type": "text"}]
                        if not is_public
                        else []
                    ) + [{"key": "Content-Type", "value": "application/json", "type": "text"}],
                    "url": {"raw": pm_url, "host": ["{{base_url}}"], "path": [p for p in oa_path.split("/") if p]},
                },
            }
            postman_items.append(pm_item)

    openapi = {
        "openapi": "3.0.3",
        "info": {
            "title": "maḥṣūl (محصول) API",
            "version": "1.0.0",
            "description": "Smarter Hydroponics & Aeroponics for Water Scarce Regions — DATANYX 2026 Problem Statement 1801.",
        },
        "servers": [{"url": "http://127.0.0.1:8000", "description": "Local Development"}],
        "components": {
            "securitySchemes": {
                "FirebaseBearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "Firebase ID Token (JWT)",
                }
            }
        },
        "paths": paths,
    }

    postman = {
        "info": {
            "name": "maḥṣūl (محصول) API v1",
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "variable": [
            {"key": "base_url", "value": "http://127.0.0.1:8000"},
            {"key": "firebase_id_token", "value": "REPLACE_WITH_FIREBASE_ID_TOKEN"},
        ],
        "item": postman_items,
    }

    (DOCS_DIR / "openapi.json").write_text(json.dumps(openapi, indent=2), encoding="utf-8")
    (DOCS_DIR / "mahsul_postman_collection.json").write_text(json.dumps(postman, indent=2), encoding="utf-8")
    print(f"Generated OpenAPI ({len(paths)} paths) and Postman collection ({len(postman_items)} requests) in docs/")


if __name__ == "__main__":
    generate_openapi_and_postman()
