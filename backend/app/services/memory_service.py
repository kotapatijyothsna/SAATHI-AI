"""Consent-based Personal Memory service."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from backend.app.models.companion import UserMemory
from backend.app.models.user import User, UserProfile
from backend.app.schemas.memory import MemoryCreate, MemoryUpdate


def is_memory_consent_enabled(user: User) -> bool:
    return bool(user.profile and user.profile.memory_consent)


def set_memory_consent(db: Session, user: User, consent: bool) -> bool:
    profile = user.profile
    if profile is None:
        profile = UserProfile(user_id=user.id, memory_consent=consent)
        db.add(profile)
    else:
        profile.memory_consent = consent
    db.commit()
    db.refresh(user)
    return bool(user.profile.memory_consent)


def list_memories(db: Session, user_id: int) -> list[UserMemory]:
    return (
        db.query(UserMemory)
        .filter(UserMemory.user_id == user_id)
        .order_by(UserMemory.updated_at.desc(), UserMemory.id.desc())
        .all()
    )


def get_memory(db: Session, user_id: int, memory_id: int) -> Optional[UserMemory]:
    return (
        db.query(UserMemory)
        .filter(UserMemory.id == memory_id, UserMemory.user_id == user_id)
        .first()
    )


def create_memory(db: Session, user: User, data: MemoryCreate) -> UserMemory:
    if not is_memory_consent_enabled(user):
        raise PermissionError("Personal Memory consent is disabled. Enable consent before saving memories.")

    existing = (
        db.query(UserMemory)
        .filter(
            UserMemory.user_id == user.id,
            UserMemory.key == data.key.strip(),
        )
        .first()
    )
    if existing:
        existing.category = data.category.strip()
        existing.value = data.value.strip()
        existing.user_approved = data.user_approved
        db.commit()
        db.refresh(existing)
        return existing

    mem = UserMemory(
        user_id=user.id,
        category=data.category.strip(),
        key=data.key.strip(),
        value=data.value.strip(),
        user_approved=data.user_approved,
    )
    db.add(mem)
    db.commit()
    db.refresh(mem)
    return mem


def update_memory(db: Session, mem: UserMemory, data: MemoryUpdate) -> UserMemory:
    updates = data.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(mem, key, value)
    db.commit()
    db.refresh(mem)
    return mem


def delete_memory(db: Session, mem: UserMemory) -> None:
    db.delete(mem)
    db.commit()
