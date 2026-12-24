import json
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.ai.agents import AGENTS, DEFAULT_AGENT
from app.ai.chat import answer_question
from app.core.access import require_readable
from app.core.security import get_current_user_payload
from app.database.models import Conversation, Message
from app.database.session import get_db

router = APIRouter(prefix="/api/chat", tags=["Chat"])

class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=4000, pattern=r"\S")
    conversation_id: Optional[str] = None
    agent: str = DEFAULT_AGENT
    # documents: search once and answer. agent: the model chooses what to look up, step by step.
    mode: Literal["documents", "agent"] = "documents"
    # Ids of uploaded documents. When given, only these are searched.
    document_ids: List[str] = Field(default_factory=list, max_length=20)

def _own_conversation(db: Session, user: dict, conversation_id: str) -> Conversation:
    """Conversations are private to the person who started them, including from administrators."""
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation session not found")
    if conv.user_id != user["user_id"]:
        raise HTTPException(status_code=403, detail="This conversation belongs to someone else")
    return conv

def _start(db: Session, user: dict, question: Question):
    """Check everything that can be refused, then return the event stream."""
    if question.agent not in AGENTS:
        raise HTTPException(status_code=422, detail=f"Unknown agent. Choose one of: {', '.join(AGENTS)}")
    document_ids = require_readable(db, user, question.document_ids) if question.document_ids else None
    if question.conversation_id:
        conv = _own_conversation(db, user, question.conversation_id)
    else:
        conv = Conversation(title=question.query.strip()[:80], user_id=user["user_id"])
        db.add(conv)
        db.commit()
    return answer_question(db, user, conv, question.query.strip(), question.agent, document_ids, question.mode)

@router.post("/stream")
def stream_answer(question: Question, user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """Server-sent events: status, text (as the model writes it), then done or error."""
    events = _start(db, user, question)
    return StreamingResponse(
        (f"data: {json.dumps(event)}\n\n" for event in events),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"}
    )

@router.post("/query")
def answer(question: Question, user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """The same as /stream, but returns only the finished answer."""
    *_, last = _start(db, user, question)
    if last["type"] == "error":
        raise HTTPException(status_code=last["status_code"], detail=last["message"])
    return last

@router.get("/agents")
def list_agents(user: dict = Depends(get_current_user_payload)):
    return [{"id": key, "name": a["name"], "description": a["description"]} for key, a in AGENTS.items()]

@router.get("/conversations")
def list_user_conversations(user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """The current user's conversations, newest first."""
    convs = db.query(Conversation).filter(Conversation.user_id == user["user_id"]).order_by(
        Conversation.created_at.desc()).limit(50)
    return [{"id": c.id, "title": c.title, "created_at": c.created_at} for c in convs]

@router.get("/conversations/{conversation_id}")
def get_conversation_history(conversation_id: str, user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    conv = _own_conversation(db, user, conversation_id)
    messages = db.query(Message).filter(Message.conversation_id == conv.id).order_by(Message.created_at.asc())
    return {
        "id": conv.id,
        "title": conv.title,
        "messages": [{"id": m.id, "sender": m.sender, "content": m.content, "metadata": m.metadata_json,
                      "created_at": m.created_at} for m in messages]
    }
