"""The full question → cited answer flow, shared by /ask and by chats."""

import asyncio
import httpx

from ..websearch import services
from ..websearch.embedding import save_to_chromadb
from .generator import LLM_MODEL, generate_answer
from .retriever import retrieve_info_from_chromadb

RESULTS_PER_PROVIDER = 3

class SearchFailed(Exception):
    """Every paper provider failed (network, rate limit, ...)."""

class GenerationFailed(Exception):
    """The LLM call failed (server down, model not pulled, ...)."""

async def answer_question(question: str, top_k: int = 5) -> dict:
    """
    Retrieve chunks for `question` (fetching and embedding papers first if the store is empty),
    then generate a cited answer. Returns {"answer": str, "sources": [...]}.
    """
    chunks = await asyncio.to_thread(retrieve_info_from_chromadb, question, top_k)
    if not chunks:
        try:
            docs = await services.search_many(question, max_results=RESULTS_PER_PROVIDER)
        except httpx.HTTPError as exc:
            raise SearchFailed(f"Paper search failed: {exc}") from exc
        await asyncio.to_thread(save_to_chromadb, docs)
        chunks = await asyncio.to_thread(retrieve_info_from_chromadb, question, top_k)

    try:
        return await generate_answer(question, chunks)
    except Exception as exc:
        raise GenerationFailed(f"LLM generation failed ({LLM_MODEL}): {exc}") from exc
