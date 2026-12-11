import asyncio
from enum import Enum

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.core.auth.dependencies import optional_user
from backend.core.auth.models.user import User
from backend.core.documents.services import document_service
from backend.db.database import get_db

from backend.rag.pipeline import GenerationFailed, SearchFailed, answer_question

from . import services
from .embedding import save_to_chromadb

router = APIRouter()

ProviderName = Enum("ProviderName", {name: name for name in services.PROVIDERS}, type=str)

@router.get("/search/{provider}")
async def search_papers(
    provider: ProviderName,  # pyright: ignore[reportInvalidTypeForm]  (enum built at runtime from the registry)
    query: str = Query(..., min_length=1),
    max_results: int = Query(5, ge=1, le=25),
    full_text: bool = Query(True, description="Download PDFs and extract their text (in memory only), then embed them"),
    open_access_only: bool = Query(True, description="OpenAlex only: return works with an open-access version"),
):
    """
    Search one provider. With full_text (default), each paper's text is fetched — falling back to
    its abstract — and stored in the vector store; otherwise only metadata is returned.
    """
    try:
        if full_text:
            docs = await services.search_with_content(
                provider.value, query, max_results, open_access_only=open_access_only
            )
            await asyncio.to_thread(save_to_chromadb, docs)
            return docs
        return await services.search(provider.value, query, max_results, open_access_only=open_access_only)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"{provider.value} request failed: {exc}") from exc

@router.get("/ask")
async def ask_question(
    question: str = Query(..., min_length=1),
    top_k: int = Query(5, ge=1, le=20),
    document_id: str | None = Query(None, description="Answer only from this uploaded document (requires sign-in)"),
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_user),
):
    """
    Answer a question from retrieved chunks. Signed in, it draws on fetched papers plus your own
    uploads, or only on `document_id`. If nothing visible is stored yet (and no document was named),
    papers are fetched for the question from the default providers and embedded first.
    """
    if document_id is not None:
        if user is None or document_service.get_document(db, user, document_id) is None:
            raise HTTPException(status_code=404, detail="Document not found")
    try:
        return await answer_question(
            question, top_k, user_id=user.id if user else None, document_id=document_id
        )
    except SearchFailed as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except GenerationFailed as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
