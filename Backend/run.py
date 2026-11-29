"""maḥṣūl — Application entrypoint (Flask dev locally, Waitress in production)"""
import os

from app import create_app
from app.config import settings

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", settings.port))
    if settings.flask_env == "development" and not os.environ.get("RENDER"):
        app.run(host="127.0.0.1", port=port, debug=True)
    else:
        from waitress import serve
        serve(app, host="0.0.0.0", port=port)
