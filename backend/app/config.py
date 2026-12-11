"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_DB_PATH = (BACKEND_DIR / "saathi.db").as_posix()
DEFAULT_INSECURE_SECRET = "dev-only-insecure-secret-change-in-env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_DIR / ".env"), str(PROJECT_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SAATHI AI"
    APP_TAGLINE: str = "Because everyone deserves a safer, smarter, and more independent life."
    ENVIRONMENT: str = "development"

    DATABASE_URL: str = f"sqlite:///{DEFAULT_DB_PATH}"

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "auto"

    SECRET_KEY: str = DEFAULT_INSECURE_SECRET
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    RATE_LIMIT_ENABLED: bool = True

    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_URL: str = "http://localhost:8000"

    DEFAULT_LANGUAGE: str = "en"
    TIMEZONE: str = "Asia/Kolkata"

    ENABLE_LOCAL_WHISPER: bool = True
    WHISPER_MODEL: str = "small"
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"

    RESEND_API_KEY: str = ""
    RESEND_FROM_EMAIL: str = "onboarding@resend.dev"

    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    def has_secure_secret_key(self) -> bool:
        key = (self.SECRET_KEY or "").strip()
        return (
            len(key) >= 32
            and key != DEFAULT_INSECURE_SECRET
            and key != "replace_with_a_secure_random_secret"
        )

    def is_gemini_configured(self) -> bool:
        key = (self.GEMINI_API_KEY or "").strip()
        return bool(key) and key != "your_gemini_api_key"

    def is_resend_configured(self) -> bool:
        return bool((self.RESEND_API_KEY or "").strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
