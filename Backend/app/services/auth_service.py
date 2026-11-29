"""
maḥṣūl — Auth service: profile synchronization and farm membership
"""
from __future__ import annotations

import logging
from typing import Optional

from app.database.connection import db
from app.database.models import Profile, FarmMember, Farm

logger = logging.getLogger(__name__)


def get_or_create_profile(claims: dict) -> Optional[Profile]:
    """
    Find or create a PostgreSQL profile for a verified Firebase user.

    IMPORTANT: Never trust user-supplied Firebase UIDs. Only use verified claims.

    Args:
        claims: Verified decoded Firebase token claims.

    Returns:
        Profile ORM instance.
    """
    firebase_uid = claims["uid"]
    email = claims.get("email")
    email_verified = claims.get("email_verified", False)
    name = claims.get("name") or claims.get("display_name")

    profile = db.session.query(Profile).filter_by(firebase_uid=firebase_uid).first()

    if profile is None:
        profile = Profile(
            firebase_uid=firebase_uid,
            email=email,
            full_name=name,
            email_verified=email_verified,
            role="farmer",  # Default role; never allow self-assignment of privileged roles
        )
        db.session.add(profile)
        db.session.commit()
        logger.info("Created new profile for firebase_uid=%s", firebase_uid)
    else:
        # Sync Firebase-managed fields
        updated = False
        if email and profile.email != email:
            profile.email = email
            updated = True
        if email_verified != profile.email_verified:
            profile.email_verified = email_verified
            updated = True
        if name and not profile.full_name:
            profile.full_name = name
            updated = True
        if updated:
            db.session.commit()

    return profile


def check_farm_access(user_id: str, farm_id: str) -> bool:
    """
    Check if a user has access to a farm (owner or member).

    Args:
        user_id: Internal PostgreSQL UUID (NOT Firebase UID).
        farm_id: Farm UUID.

    Returns:
        True if user is a member or owner.
    """
    membership = db.session.query(FarmMember).filter_by(
        farm_id=farm_id, user_id=user_id
    ).first()
    return membership is not None


def get_farm_or_403(farm_id: str, user_id: str) -> Optional[Farm]:
    """
    Get a farm if the user has access; return None otherwise.
    Administrators bypass membership check.
    """
    farm = db.session.query(Farm).filter_by(id=farm_id, is_active=True).first()
    if farm is None:
        return None
    if not check_farm_access(user_id, farm_id):
        return None
    return farm
