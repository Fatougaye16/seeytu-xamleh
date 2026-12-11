"""Documents API and upload visibility. Embeddings are faked (no model download); PDFs are real."""

import hashlib
import uuid

import chromadb
import pytest
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.core.documents.services import document_service
from backend.db.database import Base, get_db
from backend.main import app
from backend.rag import store
from backend.rag.retriever import retrieve_info_from_chromadb, visibility_filter
from backend.websearch import api as websearch_api


class HashEmbedding(EmbeddingFunction[Documents]):
    """Deterministic bag-of-words vectors: similar wording lands close, and nothing is downloaded."""

    def __init__(self) -> None:
        pass

    def __call__(self, input: Documents) -> Embeddings:
        vectors = []
        for text in input:
            v = [0.0] * 64
            for word in text.lower().split():
                v[int(hashlib.md5(word.encode()).hexdigest(), 16) % 64] += 1.0
            vectors.append(v)
        return vectors


def make_pdf(*page_texts: str) -> bytes:
    """A minimal valid PDF with one line of Helvetica text per page ('' gives a page with no text)."""
    objects: list[bytes] = []
    n = len(page_texts)
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(n))
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {n} >>".encode())
    font_id = 3 + 2 * n
    for i, text in enumerate(page_texts):
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode() if text else b""
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {4 + 2 * i} 0 R "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>".encode()
        )
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


@pytest.fixture
def collection(monkeypatch):
    client = chromadb.EphemeralClient()
    name = f"test-{uuid.uuid4().hex}"
    coll = client.create_collection(name, embedding_function=HashEmbedding())
    monkeypatch.setattr(store, "collection", coll)
    yield coll
    client.delete_collection(name)


@pytest.fixture
def client(collection):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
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
    res = client.post("/users/login", json={"username": username, "password": "password123"})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def upload(client: TestClient, auth: dict, data: bytes, filename: str = "Baobab_notes.pdf"):
    return client.post("/api/documents", files={"file": (filename, data, "application/pdf")}, headers=auth)


def test_requires_auth(client):
    assert client.get("/api/documents").status_code == 401
    assert upload(client, {}, make_pdf("hello")).status_code == 401


def test_upload_list_and_delete(client, collection):
    auth = signup(client, "ada")
    res = upload(client, auth, make_pdf("Baobab trees store water in their trunks", "They live for centuries"))
    assert res.status_code == 201, res.text
    doc = res.json()
    assert doc["title"] == "Baobab notes"
    assert doc["filename"] == "Baobab_notes.pdf"
    assert doc["page_count"] == 2
    assert doc["chunk_count"] >= 1

    stored = collection.get(where={"document_id": doc["id"]})
    assert len(stored["ids"]) == doc["chunk_count"]
    assert "Baobab trees store water" in stored["documents"][0]
    meta = stored["metadatas"][0]
    assert meta["owner_id"] and meta["source"] == "upload" and meta["title"] == "Baobab notes"

    listed = client.get("/api/documents", headers=auth).json()
    assert [d["id"] for d in listed] == [doc["id"]]

    assert client.delete(f"/api/documents/{doc['id']}", headers=auth).status_code == 204
    assert client.get("/api/documents", headers=auth).json() == []
    assert collection.get(where={"document_id": doc["id"]})["ids"] == []


@pytest.mark.parametrize(
    ("data", "status"),
    [
        (b"", 400),
        (b"just some text, not a pdf", 415),
        (b"%PDF-1.4 truncated garbage", 422),
        (make_pdf(""), 422),  # no text layer, like a scan
    ],
)
def test_rejects_unusable_files(client, collection, data, status):
    auth = signup(client, "ada")
    res = upload(client, auth, data)
    assert res.status_code == status, res.text
    assert res.json()["detail"]
    assert client.get("/api/documents", headers=auth).json() == []
    assert collection.count() == 0


def test_rejects_files_over_the_limit(client, monkeypatch):
    monkeypatch.setattr(document_service, "MAX_UPLOAD_BYTES", 100)
    auth = signup(client, "ada")
    assert upload(client, auth, make_pdf("long enough to go over one hundred bytes")).status_code == 413


def test_other_users_documents_are_invisible(client):
    ada, bob = signup(client, "ada"), signup(client, "bob")
    doc = upload(client, ada, make_pdf("private notes")).json()

    assert client.get("/api/documents", headers=bob).json() == []
    assert client.get(f"/api/documents/{doc['id']}", headers=bob).status_code == 404
    assert client.delete(f"/api/documents/{doc['id']}", headers=bob).status_code == 404
    res = client.get("/api/websearch/ask", params={"question": "q", "document_id": doc["id"]}, headers=bob)
    assert res.status_code == 404
    # Anonymous callers can't name a document either.
    assert client.get("/api/websearch/ask", params={"question": "q", "document_id": doc["id"]}).status_code == 404


def test_ask_passes_user_and_document(client, monkeypatch):
    calls = []

    async def fake_answer(question, top_k=5, **kwargs):
        calls.append(kwargs)
        return {"answer": "ok", "sources": []}

    monkeypatch.setattr(websearch_api, "answer_question", fake_answer)
    ada = signup(client, "ada")
    doc = upload(client, ada, make_pdf("notes")).json()

    assert client.get("/api/websearch/ask", params={"question": "q"}).status_code == 200
    assert client.get("/api/websearch/ask", params={"question": "q", "document_id": doc["id"]}, headers=ada).status_code == 200
    assert calls[0] == {"user_id": None, "document_id": None}
    assert calls[1]["document_id"] == doc["id"] and calls[1]["user_id"] is not None


def test_retrieval_visibility(collection):
    """Papers are shared; uploads are only ever retrieved for their owner."""
    collection.upsert(
        ids=["paper#0", "ada-doc#0", "bob-doc#0"],
        documents=["baobab paper text", "baobab ada upload", "baobab bob upload"],
        metadatas=[
            {"document_id": "paper", "source": "openalex"},
            {"document_id": "ada-doc", "source": "upload", "owner_id": 1},
            {"document_id": "bob-doc", "source": "upload", "owner_id": 2},
        ],
    )

    def ids(**kw):
        return {c["metadata"]["document_id"] for c in retrieve_info_from_chromadb("baobab", 10, visibility_filter(**kw))}

    assert ids() == {"paper"}
    assert ids(user_id=1) == {"paper", "ada-doc"}
    assert ids(user_id=2) == {"paper", "bob-doc"}
    assert ids(user_id=1, document_id="ada-doc") == {"ada-doc"}


def test_embedding_failure_is_a_clear_503_and_stores_nothing(client, collection, monkeypatch):
    def broken_embed(*args, **kwargs):
        raise TimeoutError("model download timed out")

    monkeypatch.setattr(document_service, "embed", broken_embed)
    auth = signup(client, "ada")
    res = upload(client, auth, make_pdf("some notes"))
    assert res.status_code == 503
    assert "embedding model" in res.json()["detail"]
    assert client.get("/api/documents", headers=auth).json() == []
    assert collection.count() == 0
