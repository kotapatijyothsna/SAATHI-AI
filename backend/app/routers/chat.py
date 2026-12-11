"""AI Companion Chat endpoints."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.middleware.rate_limit import limiter
from backend.app.models.user import User
from backend.app.schemas.chat import ChatMessageOut, ChatMessageRequest, ChatResponseOut
from backend.app.services import chat_service

router = APIRouter(prefix="/api/chat", tags=["AI Companion Chat"])


@router.get("/history", response_model=list[ChatMessageOut])
def read_chat_history(
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    safe_limit = max(1, min(limit, 200))
    return chat_service.get_chat_history(db, current_user.id, limit=safe_limit)


@router.post("/message", response_model=ChatResponseOut)
@limiter.limit("30/minute")
def send_chat_message(
    request: Request,
    payload: ChatMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return chat_service.process_chat_message(db, current_user, payload.message)
