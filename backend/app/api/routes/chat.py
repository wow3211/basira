from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core import limits
from app.database import get_db
from app.models.user import User
from app.services import chat_assistant
from app.services.ai_analyst import AIError
from app.services.asset_ingestion import resolve_ai_key

router = APIRouter(prefix="/api/chat", tags=["assistant"])


class ChatMessage(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=chat_assistant.MAX_CHARS)
    history: list[ChatMessage] = Field(default_factory=list, max_length=30)
    lang: str = "ar"
    ticker: str | None = Field(default=None, max_length=20)  # the stock open on the dashboard, if any


@router.post("")
def ask(payload: ChatRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Basira assistant: answers from Basira's stored data with cited sources.
    Each normal user has a daily question limit; admins have none."""
    api_key = resolve_ai_key(db)
    if not api_key:
        return {"available": False}
    limits.check_user_limit(user, "chat")
    try:
        result = chat_assistant.answer(
            db, api_key, payload.message, [m.model_dump() for m in payload.history], payload.lang, payload.ticker
        )
    except chat_assistant.ChatError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except AIError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    return {"available": True, **result}
