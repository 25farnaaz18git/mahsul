"""
maḥṣūl — SQLAlchemy database connection and session management
"""
from __future__ import annotations

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)


def init_db(app: Flask) -> None:
    """Initialize SQLAlchemy with the Flask app."""
    db.init_app(app)

    with app.app_context():
        # Import all models so SQLAlchemy knows about them
        import app.database.models  # noqa: F401


def get_db():
    """Get database session for use in services."""
    return db.session
