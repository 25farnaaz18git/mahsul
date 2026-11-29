"""
maḥṣūl — Firebase Admin SDK Authentication
Verifies Firebase ID tokens and provides decorators for route protection.
"""
from __future__ import annotations

import logging
import os
from functools import wraps
from typing import Callable, Optional

import firebase_admin
from firebase_admin import auth as firebase_auth, credentials
from flask import g, jsonify, request

from app.config import settings

logger = logging.getLogger(__name__)

_firebase_app: Optional[firebase_admin.App] = None


def initialize_firebase() -> None:
    """Initialize Firebase Admin SDK. Call once at startup."""
    global _firebase_app
    if _firebase_app is not None:
        return  # Already initialized

    cred_path = settings.google_application_credentials
    cred_json = os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    project_id = settings.firebase_project_id

    if not cred_path and not cred_json and not project_id:
        logger.warning(
            "Firebase credentials not configured. "
            "Set GOOGLE_APPLICATION_CREDENTIALS and FIREBASE_PROJECT_ID in .env"
        )
        return

    try:
        import json
        raw_json = cred_json or (cred_path if cred_path.strip().startswith("{") else "")
        if raw_json:
            cred = credentials.Certificate(json.loads(raw_json))
            _firebase_app = firebase_admin.initialize_app(cred)
        elif cred_path and os.path.exists(cred_path):
            cred = credentials.Certificate(cred_path)
            _firebase_app = firebase_admin.initialize_app(cred)
        elif project_id:
            # Use Application Default Credentials
            _firebase_app = firebase_admin.initialize_app(
                options={"projectId": project_id}
            )
        else:
            logger.error("Cannot initialize Firebase: no credentials or project ID.")
    except Exception as exc:
        logger.error("Firebase initialization failed: %s", exc)


def verify_firebase_token(id_token: str) -> dict:
    """
    Verify a Firebase ID token and return the decoded claims.

    Args:
        id_token: The Firebase ID token from the Authorization header.

    Returns:
        Decoded token claims dict with uid, email, email_verified, etc.

    Raises:
        ValueError: If token is invalid, expired, or Firebase not initialized.
    """
    if _firebase_app is None:
        raise ValueError("Firebase not initialized. Check GOOGLE_APPLICATION_CREDENTIALS.")

    try:
        decoded = firebase_auth.verify_id_token(id_token, check_revoked=False)
        return decoded
    except firebase_auth.ExpiredIdTokenError:
        raise ValueError("Firebase ID token has expired.")
    except firebase_auth.RevokedIdTokenError:
        raise ValueError("Firebase ID token has been revoked.")
    except firebase_auth.InvalidIdTokenError as exc:
        raise ValueError(f"Invalid Firebase ID token: {exc}")
    except Exception as exc:
        raise ValueError(f"Token verification failed: {exc}")


def get_token_from_header() -> Optional[str]:
    """Extract Bearer token from Authorization header."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip()
    return None


def require_auth(f: Callable) -> Callable:
    """
    Decorator: verify Firebase ID token, load/create PostgreSQL profile,
    attach to flask.g for use in the route.

    Sets:
        g.firebase_uid — verified UID from Firebase
        g.user — Profile ORM object (or None if DB unavailable)
        g.claims — full decoded token claims
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        token = get_token_from_header()
        if not token:
            return jsonify({
                "error": {"code": "unauthorized", "message": "Authorization header required"},
                "meta": {}
            }), 401

        try:
            claims = verify_firebase_token(token)
        except ValueError as exc:
            return jsonify({
                "error": {"code": "unauthorized", "message": str(exc)},
                "meta": {}
            }), 401

        g.firebase_uid = claims["uid"]
        g.claims = claims

        # Load or create PostgreSQL profile
        try:
            from app.services.auth_service import get_or_create_profile
            g.user = get_or_create_profile(claims)
        except Exception as exc:
            logger.error("Profile sync failed: %s", exc)
            g.user = None

        return f(*args, **kwargs)

    return decorated


def require_role(*roles: str) -> Callable:
    """
    Decorator factory: require the user to have one of the specified roles.
    Must be used after @require_auth.
    """
    def decorator(f: Callable) -> Callable:
        @wraps(f)
        def decorated(*args, **kwargs):
            user = getattr(g, "user", None)
            if user is None:
                return jsonify({
                    "error": {"code": "unauthorized", "message": "Authentication required"},
                    "meta": {}
                }), 401
            if user.role not in roles:
                return jsonify({
                    "error": {"code": "forbidden", "message": f"Role required: {', '.join(roles)}"},
                    "meta": {}
                }), 403
            return f(*args, **kwargs)
        return decorated
    return decorator


def require_farm_access(f: Callable) -> Callable:
    """
    Decorator: verify user has access to the farm_id in the request.
    Looks for farm_id in URL kwargs, JSON body, or query string.
    Must be used after @require_auth.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        from app.services.auth_service import check_farm_access

        farm_id = (
            kwargs.get("farm_id")
            or (request.get_json(silent=True) or {}).get("farm_id")
            or request.form.get("farm_id")
            or request.args.get("farm_id")
        )

        if not farm_id:
            return jsonify({
                "error": {"code": "bad_request", "message": "farm_id required"},
                "meta": {}
            }), 400

        user = getattr(g, "user", None)
        if user is None:
            return jsonify({
                "error": {"code": "unauthorized", "message": "Authentication required"},
                "meta": {}
            }), 401

        # Administrators can access any farm
        if user.role == "administrator":
            return f(*args, **kwargs)

        if not check_farm_access(user.id, farm_id):
            return jsonify({
                "error": {"code": "forbidden", "message": "Not a member of this farm"},
                "meta": {}
            }), 403

        return f(*args, **kwargs)

    return decorated
