"""Authentication and user profile endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.middleware.rate_limit import limiter
from backend.app.models.user import User, UserProfile
from backend.app.schemas.auth import (
    TokenResponse,
    UserLoginRequest,
    UserOut,
    UserProfileUpdate,
    UserRegisterRequest,
)
from backend.app.utils.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("20/minute")
def register_user(request: Request, payload: UserRegisterRequest, db: Session = Depends(get_db)):
    normalized_email = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        preferred_language=payload.preferred_language,
        timezone=payload.timezone,
        living_situation=payload.living_situation,
    )
    db.add(profile)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
@limiter.limit("20/minute")
def login_user(request: Request, payload: UserLoginRequest, db: Session = Depends(get_db)):
    normalized_email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This user account is inactive.",
        )

    token = create_access_token(user.id)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.put("/profile", response_model=UserOut)
def update_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()

    profile = current_user.profile
    if profile is None:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)

    profile_fields = (
        "preferred_language",
        "timezone",
        "living_situation",
        "phone_number",
        "bio",
        "notifications_enabled",
        "font_scale",
        "high_contrast",
        "captions_enabled",
        "speech_rate",
        "elderly_mode",
        "low_literacy_mode",
        "emergency_escalation_enabled",
        "escalation_delay_minutes",
        "sos_test_mode_default",
        "home_address",
        "preferred_hospital",
        "emergency_medical_notes",
        "share_address_in_emergency",
        "share_medical_notes_in_emergency",
        "monitoring_enabled",
        "location_sharing_enabled",
        "safety_paused",
        "safety_paused_until",
        "safety_pause_reason",
        "share_daily_summary",
    )
    for field_name in profile_fields:
        val = getattr(payload, field_name)
        if val is not None:
            setattr(profile, field_name, val)

    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)
