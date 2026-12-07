import uuid

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.core.i18n import request_lang
from app.core.permissions import get_current_user
from app.core.ratelimit import check_rate
from app.core.responses import ok
from app.db.session import get_db
from app.models import ChatMessage, ChatSession, User
from app.services import chat_service

router = APIRouter(prefix="/chat", tags=["chat"])


class SessionIn(BaseModel):
    scheme_id: uuid.UUID | None = None


class MessageIn(BaseModel):
    message: str = Field(min_length=2, max_length=1000)


class FeedbackIn(BaseModel):
    feedback: str = Field(pattern="^(HELPFUL|NOT_HELPFUL)$")


@router.post("/sessions", status_code=201)
def create_session(body: SessionIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(chat_service.session_out(chat_service.create_session(db, user, body.scheme_id)))


@router.get("/sessions")
def list_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(ChatSession).where(ChatSession.user_id == user.id)
                      .order_by(ChatSession.updated_at.desc()).limit(50))
    return ok({"items": [chat_service.session_out(s) for s in rows]})


@router.get("/sessions/{session_id}/messages")
def list_messages(session_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = chat_service.get_owned(db, user, session_id)
    rows = db.scalars(select(ChatMessage).where(ChatMessage.session_id == s.id).order_by(ChatMessage.created_at))
    return ok({"session": chat_service.session_out(s), "items": [chat_service.message_out(m) for m in rows]})


@router.post("/sessions/{session_id}/messages")
def ask(session_id: uuid.UUID, body: MessageIn, request: Request, lang: str | None = None,
        user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_rate(f"chat:{user.id}", 20, 60)
    s = chat_service.get_owned(db, user, session_id)
    msg = chat_service.ask(db, user, s, body.message.strip(), lang=request_lang(request, lang, user))
    return ok(chat_service.message_out(msg))


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = chat_service.get_owned(db, user, session_id)
    db.delete(s)
    db.commit()


@router.post("/messages/{message_id}/feedback", status_code=204)
def feedback(message_id: uuid.UUID, body: FeedbackIn, user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    m = db.get(ChatMessage, message_id)
    if not m or m.role != "assistant":
        raise not_found("Message")
    chat_service.get_owned(db, user, m.session_id)
    m.feedback = body.feedback
    db.commit()
