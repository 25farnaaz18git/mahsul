"""maḥṣūl — Local development entrypoint (Waitress / Flask)"""
from app import create_app
from app.config import settings

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=settings.port, debug=(settings.flask_env == "development"))
