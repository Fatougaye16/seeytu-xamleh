"""Chat persistence. Every function is scoped to a user: another user's chat behaves as missing."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ...auth.models.user import User
from ..models.chat import Conversation, Message

TITLE_MAX = 80


def title_from_question(question: str) -> str:
    q = " ".join(question.split())
    return q if len(q) <= TITLE_MAX else q[: TITLE_MAX - 1].rstrip() + "…"


def list_chats(db: Session, user: User, limit: int = 50, offset: int = 0) -> list[Conversation]:
    stmt = (
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .options(selectinload(Conversation.messages))
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt))


def get_chat(db: Session, user: User, chat_id: str | None) -> Conversation | None:
    stmt = select(Conversation).where(Conversation.id == chat_id, Conversation.user_id == user.id)
    return db.scalars(stmt).first()


def create_chat(
    db: Session, user: User, title: str | None = None, document_id: str | None = None
) -> Conversation:
    chat = Conversation(user_id=user.id, title=(title or "").strip() or "New chat", document_id=document_id)
    db.add(chat)
    db.commit()
    db.refresh(chat)
    return chat


def rename_chat(db: Session, chat: Conversation, title: str) -> Conversation:
    chat.title = title.strip()
    chat.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(chat)
    return chat


def delete_chat(db: Session, chat: Conversation) -> None:
    db.delete(chat)  # messages go with it (cascade)
    db.commit()


def add_exchange(
    db: Session,
    chat: Conversation,
    question: str,
    answer: str,
    sources: list[dict],
    duration_ms: int | None = None,
) -> tuple[Message, Message]:
    """Store a question and its answer together, so a chat never holds a question without its answer."""
    next_position = (
        db.scalar(select(func.max(Message.position)).where(Message.conversation_id == chat.id)) or 0
    ) + 1
    now = datetime.now(UTC)
    asked = Message(
        conversation_id=chat.id, position=next_position, role="user", content=question, created_at=now
    )
    answered = Message(
        conversation_id=chat.id,
        position=next_position + 1,
        role="assistant",
        content=answer,
        sources=sources,
        duration_ms=duration_ms,
        created_at=now,
    )
    db.add_all([asked, answered])

    if next_position == 1 and chat.title == "New chat":
        chat.title = title_from_question(question)
    chat.updated_at = now

    db.commit()
    db.refresh(asked)
    db.refresh(answered)
    db.refresh(chat)
    return asked, answered
