"""FastAPI application entry point for SAATHI AI."""

import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text
from sqlalchemy.orm import Session

# Ensure project root is on sys.path so `agents` and `backend` resolve regardless of cwd
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app import models  # noqa: F401 - register all 12 ORM models
from backend.app.config import get_settings
from backend.app.database import Base, engine, get_db
from backend.app.middleware.rate_limit import limiter
from backend.app.middleware.security_headers import SecurityHeadersMiddleware
from backend.app.routers import (
    auth,
    care_journeys_v1,
    chat,
    dashboard,
    family,
    household,
    journeys,
    medications,
    notifications,
    reminders,
    routines,
    safety,
    social,
    tasks,
    voice,
)
from backend.app.services.scheduler_service import shutdown_scheduler, start_scheduler
from backend.app.utils.logging_config import configure_logging

settings = get_settings()
configure_logging(settings.ENVIRONMENT)
logger = logging.getLogger("saathi.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.is_production() and not settings.has_secure_secret_key():
        logger.warning(
            "SECURITY WARNING: Running in production mode without a strong 32+ char SECRET_KEY!"
        )
    Base.metadata.create_all(bind=engine)
    start_scheduler()
    logger.info("SAATHI AI started (environment=%s)", settings.ENVIRONMENT)
    yield
    shutdown_scheduler()
    logger.info("SAATHI AI shutdown complete.")


app = FastAPI(
    title=settings.APP_NAME,
    description=settings.APP_TAGLINE,
    version="3.0.0-production-ready",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

allowed_origins = settings.cors_origins_list()

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(Exception)
async def safe_unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal error occurred. Please try again."},
    )


app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(chat.router)
app.include_router(reminders.router)
app.include_router(medications.router)
app.include_router(routines.router)
app.include_router(household.router)
app.include_router(safety.router)
app.include_router(social.router)
app.include_router(tasks.router)
app.include_router(journeys.router)
app.include_router(care_journeys_v1.router)
app.include_router(family.router)
app.include_router(voice.router)
app.include_router(notifications.router)


@app.get("/", tags=["Health"])
def root_status():
    return {
        "app": settings.APP_NAME,
        "status": "ok",
        "environment": settings.ENVIRONMENT,
        "health": "/api/health",
        "docs": "/docs",
    }


@app.get("/api/health", tags=["Health"])
def health_check(db: Session = Depends(get_db)):
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "app": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "phase": "phase_3",
        "ai_configured": settings.is_gemini_configured(),
        "email_configured": settings.is_email_configured(),
        "email_provider": settings.email_provider(),
        "sender_email": settings.sender_address() or None,
        "whisper": {
            "enabled": settings.ENABLE_LOCAL_WHISPER,
            "model": settings.WHISPER_MODEL,
            "device": settings.WHISPER_DEVICE,
            "compute_type": settings.WHISPER_COMPUTE_TYPE,
        },
        "ai_notice": (
            None
            if settings.is_gemini_configured()
            else "GEMINI_API_KEY not configured. Non-AI features work normally; set GEMINI_API_KEY in backend/.env to enable Gemini AI."
        ),
    }
