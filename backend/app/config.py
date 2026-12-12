"""Application configuration using Pydantic Settings."""

from email.utils import parseaddr
from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_DB_PATH = (BACKEND_DIR / "saathi.db").as_posix()
DEFAULT_INSECURE_SECRET = "dev-only-insecure-secret-change-in-env"
CONSUMER_EMAIL_DOMAINS = {
    "gmail.com",
    "googlemail.com",
    "yahoo.com",
    "outlook.com",
    "hotmail.com",
    "live.com",
    "icloud.com",
    "aol.com",
}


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
    CORS_ORIGINS: str = ""
    SAATHI_DEMO_MODE: bool = False

    DEFAULT_LANGUAGE: str = "en"
    TIMEZONE: str = "Asia/Kolkata"

    ENABLE_LOCAL_WHISPER: bool = True
    WHISPER_MODEL: str = "small"
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"

    RESEND_API_KEY: str = ""
    EMAIL_FROM: str = Field(
        default="SAATHI AI <onboarding@resend.dev>",
        validation_alias=AliasChoices("EMAIL_FROM", "RESEND_FROM_EMAIL"),
    )

    # Gmail / any SMTP server. Easiest way to email ANY recipient (Resend's test sender only reaches
    # your own Resend account inbox). For Gmail use an App Password: https://myaccount.google.com/apppasswords
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_NAME: str = "SAATHI AI"

    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    def cors_origins_list(self) -> list[str]:
        origins: list[str] = []
        seen: set[str] = set()

        def _add(raw: str) -> None:
            cleaned = (raw or "").strip().rstrip("/")
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                origins.append(cleaned)

        for item in (self.CORS_ORIGINS or "").split(","):
            _add(item)

        frontend_origin = (self.FRONTEND_URL or "").strip().rstrip("/")
        if frontend_origin:
            is_local_default = frontend_origin in ("http://localhost:5173", "http://127.0.0.1:5173")
            if not self.is_production() or not is_local_default:
                _add(frontend_origin)

        if not self.is_production():
            _add("http://localhost:5173")
            _add("http://127.0.0.1:5173")

        return origins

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

    def sender_address(self) -> str:
        _, addr = parseaddr((self.EMAIL_FROM or "").strip())
        return addr.strip().lower()

    def sender_domain(self) -> str:
        addr = self.sender_address()
        return addr.split("@", 1)[1] if "@" in addr else ""

    def validate_sender_identity(self) -> tuple[bool, str, str]:
        """Validate Resend sender domain policy and return `(ok, mode, notice)`."""
        raw_from = (self.EMAIL_FROM or "").strip()
        addr = self.sender_address()
        domain = self.sender_domain()

        if not raw_from or not addr or "@" not in addr or "." not in domain:
            return (
                False,
                "unconfigured",
                "EMAIL_FROM is missing or invalid. Set a verified domain sender or SAATHI AI <onboarding@resend.dev>.",
            )
        if domain in CONSUMER_EMAIL_DOMAINS:
            return (
                False,
                "invalid_consumer_domain",
                f"Consumer domain '@{domain}' cannot be verified in Resend. Use a verified custom domain or 'SAATHI AI <onboarding@resend.dev>'.",
            )
        if addr == "onboarding@resend.dev":
            return (
                True,
                "onboarding_test",
                "Using Resend test sender (onboarding@resend.dev): delivers to your Resend account email or delivered@resend.dev; verify a custom domain in Resend to email external recipients.",
            )
        return (
            True,
            "custom_domain",
            f"Sending from custom domain '@{domain}' (must be verified in your Resend dashboard).",
        )

    def is_resend_key_configured(self) -> bool:
        key = (self.RESEND_API_KEY or "").strip()
        return bool(key) and key != "your_resend_api_key"

    def is_smtp_configured(self) -> bool:
        return bool((self.SMTP_USER or "").strip()) and bool((self.SMTP_PASSWORD or "").strip())

    def email_provider(self) -> str:
        if self.is_smtp_configured():
            return "smtp"
        if self.is_resend_key_configured():
            return "resend"
        return "none"

    def is_email_configured(self) -> bool:
        if self.is_smtp_configured():
            return True
        sender_ok, _, _ = self.validate_sender_identity()
        return self.is_resend_key_configured() and sender_ok


@lru_cache
def get_settings() -> Settings:
    return Settings()
