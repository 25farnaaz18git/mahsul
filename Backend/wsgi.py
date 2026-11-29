"""maḥṣūl — Production WSGI entrypoint (Gunicorn / Waitress)"""
from app import create_app

app = create_app()
