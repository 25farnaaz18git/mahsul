"""
maḥṣūl (محصول) — Application configuration
Reads from environment variables / .env file
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Database ---
    database_url: str = "postgresql+psycopg://mahsul_app:mahsul_pass@localhost:5432/mahsul_db"
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "mahsul_db"
    db_user: str = "mahsul_app"
    db_password: str = ""

    # --- Firebase ---
    firebase_project_id: str = ""
    google_application_credentials: str = ""

    # --- AI ---
    gemini_api_key: str = ""
    gemini_api_key_1: str = ""
    gemini_api_key_2: str = ""
    gemini_api_key_3: str = ""
    openai_api_key: str = ""
    ai_provider: str = "gemini"
    llm_model: str = "gemini-3-flash-preview"
    transcription_model: str = "gemini-3-flash-preview"
    gemini_thinking_budget: int = 64

    # --- ElevenLabs Voice AI ---
    elevenlabs_api_key: str = ""
    elevenlabs_stt_model: str = "scribe_v2"
    elevenlabs_tts_model: str = "eleven_flash_v2_5"
    elevenlabs_voice_id_ar: str = ""
    elevenlabs_voice_id_hi: str = ""
    elevenlabs_voice_id_en: str = ""
    voice_provider: str = "elevenlabs"
    voice_enabled: bool = True
    max_audio_duration_sec: int = 60
    max_tts_chars: int = 1200

    # --- Security ---
    secret_key: str = "dev-secret-change-in-production"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # --- Storage ---
    model_dir: str = "./models"
    data_dir: str = "./data"
    upload_dir: str = "./uploads"

    # --- OCR ---
    tesseract_cmd: str = "tesseract"

    # --- Upload Limits ---
    max_csv_upload_mb: int = 10
    max_csv_rows: int = 50000
    max_image_upload_mb: int = 10
    max_audio_upload_mb: int = 15

    # --- App ---
    demo_mode: bool = False
    port: int = 8000
    flask_env: str = "development"

    @field_validator("database_url", mode="before")
    @classmethod
    def build_db_url(cls, v: str, info) -> str:
        # Normalize Render/Neon/Supabase postgres:// or postgresql:// URLs to psycopg v3
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("postgres://"):
                return "postgresql+psycopg://" + v[len("postgres://"):]
            if v.startswith("postgresql://"):
                return "postgresql+psycopg://" + v[len("postgresql://"):]
        return v

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        target = self.upload_dir
        if os.environ.get("VERCEL") and target == "./uploads":
            target = "/tmp/mahsul_uploads"
        p = Path(target)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def model_path(self) -> Path:
        p = Path(self.model_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def data_path(self) -> Path:
        p = Path(self.data_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p


settings = Settings()
