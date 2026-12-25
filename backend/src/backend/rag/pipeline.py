"""The full question → cited answer flow, shared by /ask and by chats."""

import asyncio
import httpx

from ..websearch import services
from ..websearch.embedding import save_to_chromadb
from .found import found_answer
from .generator import LLM_MODEL, generate_answer
from .retriever import retrieve_info_from_chromadb, visibility_filter

RESULTS_PER_PROVIDER = 3

class SearchFailed(Exception):
    """Every paper provider failed (network, rate limit, ...)."""

class GenerationFailed(Exception):
    """The LLM call failed (server down, model not pulled, ...)."""

async def answer_question(
    question: str,
    top_k: int = 5,
    *,
    user_id: int | None = None,
    document_id: str | None = None,
    search_papers: bool = False,
) -> dict:
    """
    Retrieve chunks for `question`, then generate a cited answer.
    Returns {"answer": str, "sources": [...], "found": bool}; `found` is False when the sources had no answer.

    Draws on fetched papers plus the user's own uploads, or only `document_id` when given (the
    caller must check ownership). When nothing visible is stored yet, papers are fetched and
    embedded first; that never happens for a question about one specific document. `search_papers`
    fetches new papers even when some are already stored.
    """
    where = visibility_filter(user_id, document_id)
    skip_stored = search_papers and document_id is None
    chunks = [] if skip_stored else await asyncio.to_thread(retrieve_info_from_chromadb, question, top_k, where)
    if not chunks and document_id is None:
        try:
            docs = await services.search_many(question, max_results=RESULTS_PER_PROVIDER)
        except httpx.HTTPError as exc:
            raise SearchFailed(f"Paper search failed: {exc}") from exc
        await asyncio.to_thread(save_to_chromadb, docs)
        chunks = await asyncio.to_thread(retrieve_info_from_chromadb, question, top_k, where)

    try:
        result = await generate_answer(question, chunks)
    except Exception as exc:
        raise GenerationFailed(f"LLM generation failed ({LLM_MODEL}): {exc}") from exc
    return {**result, "found": bool(chunks) and await found_answer(question, result["answer"])}
