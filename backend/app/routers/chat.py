"""AI Companion Chat endpoints with async execution and SSE streaming."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.middleware.rate_limit import limiter
from backend.app.models.user import User
from backend.app.schemas.chat import (
    ChatConfirmRequest,
    ChatMessageOut,
    ChatMessageRequest,
    ChatResponseOut,
)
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
async def send_chat_message(
    request: Request,
    payload: ChatMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await chat_service.process_chat_message_async(
        db,
        current_user,
        payload.message,
        require_confirmation=payload.require_confirmation,
    )


@router.post("/stream")
@limiter.limit("30/minute")
async def stream_chat_message(
    request: Request,
    payload: ChatMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return StreamingResponse(
        chat_service.stream_chat_message_events(
            db,
            current_user,
            payload.message,
            require_confirmation=payload.require_confirmation,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/confirm", response_model=ChatResponseOut)
@limiter.limit("30/minute")
def confirm_chat_actions(
    request: Request,
    payload: ChatConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return chat_service.confirm_chat_actions(db, current_user, payload)
