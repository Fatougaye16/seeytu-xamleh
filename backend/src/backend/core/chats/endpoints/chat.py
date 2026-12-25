import time

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from ....db.database import get_db
from ....rag.pipeline import GenerationFailed, SearchFailed, answer_question
from ...auth.dependencies import require_user
from ...auth.models.user import User
from ..models.chat import Conversation
from ..schemas.chat import ChatCreate, ChatDetail, ChatSummary, ChatUpdate, ExchangeOut, MessageCreate
from ..services import chat_service
from ...documents.services import document_service

router = APIRouter(prefix="/api/chats", tags=["chats"])


def _owned_chat(chat_id: str, db: Session, user: User) -> Conversation:
    chat = chat_service.get_chat(db, user, chat_id)
    if chat is None: 
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found")
    return chat


def _check_document(document_id: str | None, db: Session, user: User) -> None:
    if document_id is not None and document_service.get_document(db, user, document_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")


@router.get("", response_model=list[ChatDetail])
def list_chats(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    return chat_service.list_chats(db, user, limit, offset)


@router.post("", response_model=ChatSummary, status_code=status.HTTP_201_CREATED)
def create_chat(body: ChatCreate, db: Session = Depends(get_db), user: User = Depends(require_user)):
    _check_document(body.document_id, db, user)
    return chat_service.create_chat(db, user, body.title, body.document_id)


@router.get("/{chat_id}", response_model=ChatDetail)
def get_chat(chat_id: str, db: Session = Depends(get_db), user: User = Depends(require_user)):
    return _owned_chat(chat_id, db, user)


@router.patch("/{chat_id}", response_model=ChatSummary)
def rename_chat(
    chat_id: str, body: ChatUpdate, db: Session = Depends(get_db), user: User = Depends(require_user)
):
    return chat_service.rename_chat(db, _owned_chat(chat_id, db, user), body.title)


@router.delete("/{chat_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat(chat_id: str, db: Session = Depends(get_db), user: User = Depends(require_user)):
    chat_service.delete_chat(db, _owned_chat(chat_id, db, user))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{chat_id}/messages", response_model=ExchangeOut, status_code=status.HTTP_201_CREATED)
async def send_message(
    chat_id: str, body: MessageCreate, db: Session = Depends(get_db), user: User = Depends(require_user)
):
    chat = _owned_chat(chat_id, db, user)
    question = body.question.strip()
    document_id = body.document_id or chat.document_id
    _check_document(document_id, db, user)

    started = time.perf_counter()
    try:
        result = await answer_question(
            question, body.top_k, user_id=user.id, document_id=document_id, search_papers=body.search_papers
        )
    except SearchFailed as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except GenerationFailed as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    duration_ms = round((time.perf_counter() - started) * 1000)

    asked, answered = chat_service.add_exchange(
        db, chat, question, result["answer"], result["sources"], duration_ms
    )
    offer_search = not (result["found"] or body.search_papers or document_id)
    return {"chat": chat, "question": asked, "answer": answered, "offer_search": offer_search}
