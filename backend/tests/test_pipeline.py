"""When the pipeline fetches papers, and what it reports as found. Search, store and LLM are stubbed."""

import asyncio

import pytest

from backend.rag import pipeline

CHUNKS = [{"id": "W1#0", "text": "t", "metadata": {}, "distance": 0.1}]


@pytest.fixture
def searches(monkeypatch):
    calls = []

    async def search_many(question, max_results):
        calls.append(question)
        return []

    async def generate_answer(question, chunks):
        return {"answer": "a", "sources": []}

    async def found_answer(question, answer):
        return True

    monkeypatch.setattr(pipeline.services, "search_many", search_many)
    monkeypatch.setattr(pipeline, "save_to_chromadb", lambda docs: 0)
    monkeypatch.setattr(pipeline, "retrieve_info_from_chromadb", lambda *_: CHUNKS)
    monkeypatch.setattr(pipeline, "generate_answer", generate_answer)
    monkeypatch.setattr(pipeline, "found_answer", found_answer)
    return calls


@pytest.mark.parametrize(
    ("options", "expected"),
    [({}, []), ({"search_papers": True}, ["q"]), ({"search_papers": True, "document_id": "d"}, [])],
)
def test_papers_are_fetched_only_when_asked(searches, options, expected):
    assert asyncio.run(pipeline.answer_question("q", **options))["found"] is True
    assert searches == expected


def test_nothing_retrieved_is_not_found(searches, monkeypatch):
    monkeypatch.setattr(pipeline, "retrieve_info_from_chromadb", lambda *_: [])
    assert asyncio.run(pipeline.answer_question("q"))["found"] is False
