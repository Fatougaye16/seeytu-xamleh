import asyncio
from enum import Enum

import httpx
from fastapi import APIRouter, HTTPException, Query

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
async def ask_question(question: str = Query(..., min_length=1), top_k: int = Query(5, ge=1, le=20)):
    """
    Answer a question from retrieved chunks. If the vector store has nothing yet (empty, or wiped
    by a restart), fetch papers for the question from the default providers, embed them, then retrieve.
    """
    try:
        return await answer_question(question, top_k)
    except SearchFailed as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except GenerationFailed as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
