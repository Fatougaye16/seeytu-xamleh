"""Chats API: ownership, persistence and error handling. The RAG call is stubbed (no LLM, no network)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.core.chats.endpoints import chat as chat_endpoints
from backend.db.database import Base, get_db
from backend.main import app
from backend.rag.pipeline import GenerationFailed

SOURCES = [{"number": 1, "document_id": "W1", "title": "Active RAG", "content_type": "full_text", "passage": "…"}]


@pytest.fixture
def client(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    async def fake_answer(question: str, top_k: int = 5, **_: object) -> dict:
        return {"answer": f"Answer to: {question} [1]", "sources": SOURCES, "found": True}

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(chat_endpoints, "answer_question", fake_answer)
    yield TestClient(app)
    app.dependency_overrides.clear()


def signup(client: TestClient, username: str) -> dict:
    client.post(
        "/users/register",
        json={
            "first_name": "Test", "last_name": "User", "username": username,
            "email": f"{username}@example.com", "hashed_password": "password123", "created_at": "2026-01-01",
        },
    )
    res = client.post(
        "/users/login",
        json={"username": username, "password": "password123"},
    )
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_requires_auth(client):
    assert client.get("/api/chats").status_code == 401
    assert client.get("/api/chats", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_full_chat_lifecycle(client):
    auth = signup(client, "ada")

    chat = client.post("/api/chats", json={}, headers=auth).json()
    assert chat["title"] == "New chat"

    res = client.post(f"/api/chats/{chat['id']}/messages", json={"question": "How does RAG work?"}, headers=auth)
    assert res.status_code == 201
    body = res.json()
    assert body["chat"]["title"] == "How does RAG work?"  # titled from the first question
    assert body["question"]["role"] == "user"
    assert body["answer"]["role"] == "assistant"
    assert body["answer"]["sources"][0]["title"] == "Active RAG"
    assert body["answer"]["duration_ms"] >= 0

    client.post(f"/api/chats/{chat['id']}/messages", json={"question": "And CRAG?"}, headers=auth)

    detail = client.get(f"/api/chats/{chat['id']}", headers=auth).json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant", "user", "assistant"]
    assert detail["messages"][2]["content"] == "And CRAG?"
    assert detail["title"] == "How does RAG work?"  # a follow-up doesn't retitle

    renamed = client.patch(f"/api/chats/{chat['id']}", json={"title": "RAG basics"}, headers=auth).json()
    assert renamed["title"] == "RAG basics"

    assert [c["id"] for c in client.get("/api/chats", headers=auth).json()] == [chat["id"]]

    assert client.delete(f"/api/chats/{chat['id']}", headers=auth).status_code == 204
    assert client.get(f"/api/chats/{chat['id']}", headers=auth).status_code == 404
    assert client.get("/api/chats", headers=auth).json() == []


def test_list_is_most_recent_first(client):
    auth = signup(client, "grace")
    first = client.post("/api/chats", json={"title": "first"}, headers=auth).json()
    second = client.post("/api/chats", json={"title": "second"}, headers=auth).json()
    client.post(f"/api/chats/{first['id']}/messages", json={"question": "bump"}, headers=auth)
    assert [c["id"] for c in client.get("/api/chats", headers=auth).json()] == [first["id"], second["id"]]


def test_other_users_chats_are_invisible(client):
    owner = signup(client, "alan")
    intruder = signup(client, "eve")
    chat = client.post("/api/chats", json={"title": "private"}, headers=owner).json()

    assert client.get("/api/chats", headers=intruder).json() == []
    for method, path, kwargs in [
        ("get", f"/api/chats/{chat['id']}", {}),
        ("patch", f"/api/chats/{chat['id']}", {"json": {"title": "x"}}),
        ("delete", f"/api/chats/{chat['id']}", {}),
        ("post", f"/api/chats/{chat['id']}/messages", {"json": {"question": "hi"}}),
    ]:
        assert getattr(client, method)(path, headers=intruder, **kwargs).status_code == 404
    assert client.get(f"/api/chats/{chat['id']}", headers=owner).status_code == 200


def test_failed_answer_stores_nothing(client, monkeypatch):
    auth = signup(client, "linus")
    chat = client.post("/api/chats", json={}, headers=auth).json()

    async def broken(question: str, top_k: int = 5, **_: object) -> dict:
        raise GenerationFailed("LLM generation failed (ollama:x): connection refused")

    monkeypatch.setattr(chat_endpoints, "answer_question", broken)
    res = client.post(f"/api/chats/{chat['id']}/messages", json={"question": "hello"}, headers=auth)
    assert res.status_code == 503
    assert "connection refused" in res.json()["detail"]

    detail = client.get(f"/api/chats/{chat['id']}", headers=auth).json()
    assert detail["messages"] == []
    assert detail["title"] == "New chat"


def test_validation(client):
    auth = signup(client, "barbara")
    chat = client.post("/api/chats", json={}, headers=auth).json()
    assert client.post(f"/api/chats/{chat['id']}/messages", json={"question": ""}, headers=auth).status_code == 422
    assert client.patch(f"/api/chats/{chat['id']}", json={"title": ""}, headers=auth).status_code == 422


def test_list_includes_messages(client):
    auth = signup(client, "mary")
    chat = client.post("/api/chats", json={}, headers=auth).json()
    client.post(f"/api/chats/{chat['id']}/messages", json={"question": "hi"}, headers=auth)
    assert [m["content"] for m in client.get("/api/chats", headers=auth).json()[0]["messages"]][0] == "hi"


def test_chat_about_unknown_document_is_refused(client):
    auth = signup(client, "joan")
    assert client.post("/api/chats", json={"document_id": "nope"}, headers=auth).status_code == 404


def test_offers_to_search_once_when_nothing_is_found(client, monkeypatch):
    auth = signup(client, "katherine")
    chat = client.post("/api/chats", json={}, headers=auth).json()

    async def not_found(question: str, top_k: int = 5, **_: object) -> dict:
        return {"answer": "The sources don't cover this.", "sources": SOURCES, "found": False}

    monkeypatch.setattr(chat_endpoints, "answer_question", not_found)
    ask = lambda **body: client.post(  # noqa: E731
        f"/api/chats/{chat['id']}/messages", json={"question": "hi", **body}, headers=auth
    ).json()
    assert ask()["offer_search"] is True
    assert ask(search_papers=True)["offer_search"] is False
