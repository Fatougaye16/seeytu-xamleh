"""Uploaded documents: validate, extract, chunk, embed, and keep SQLite and ChromaDB in step.

Every function is scoped to a user: another user's document behaves as missing.
"""

import os
from pathlib import PurePath

from sqlalchemy import select
from sqlalchemy.orm import Session

from ....rag import store
from ....rag.pdf import UnreadablePdf, extract_pdf_pages
from ....rag.retriever import UPLOAD_SOURCE
from ....websearch.chunking import chunk_document
from ...auth.models.user import User
from ..models.document import Document, _uuid

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
_UPSERT_BATCH = 256  # Chroma caps how many records one upsert may carry


class UploadRejected(Exception):
    """The upload can't be stored. `status` is the HTTP status to answer with."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def title_from_filename(filename: str) -> str:
    stem = PurePath(filename).stem.replace("_", " ").strip()
    title = " ".join(stem.split()) or "Untitled document"
    return title[:200]


def prepare(filename: str, data: bytes) -> tuple[str, list[str]]:
    """
    Check the upload and extract its text. CPU-bound: run it with asyncio.to_thread.

    Returns (document text, pages). Raises UploadRejected for anything we can't use.
    """
    if not data:
        raise UploadRejected(400, "The file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise UploadRejected(413, f"The file is larger than {MAX_UPLOAD_MB} MB.")
    if not data.startswith(b"%PDF"):
        raise UploadRejected(415, f"“{filename}” isn’t a PDF. Only PDF files are supported for now.")
    try:
        pages = extract_pdf_pages(data)
    except UnreadablePdf:
        raise UploadRejected(422, f"“{filename}” couldn’t be opened. It may be damaged or password-protected.") from None

    text = "\n\n".join(p.strip() for p in pages if p.strip())
    if not text:
        raise UploadRejected(
            422,
            f"“{filename}” has no text we can read. It’s probably a scan or made of images; "
            "scanned documents aren’t supported yet.",
        )
    return text, pages


def embed(document_id: str, owner_id: int, title: str, text: str) -> int:
    """Chunk and store the text in ChromaDB, tagged with the owner. CPU-bound. Returns the chunk count."""
    chunks = chunk_document(
        {"id": document_id, "content": text, "title": title, "source": UPLOAD_SOURCE, "content_type": "full_text"}
    )
    for chunk in chunks:
        chunk["metadata"]["owner_id"] = owner_id
    for i in range(0, len(chunks), _UPSERT_BATCH):
        batch = chunks[i : i + _UPSERT_BATCH]
        store.collection.upsert(
            ids=[c["id"] for c in batch],
            documents=[c["text"] for c in batch],
            metadatas=[c["metadata"] for c in batch],
        )
    return len(chunks)


def remove_chunks(document_id: str) -> None:
    store.collection.delete(where={"document_id": document_id})


def new_document_id() -> str:
    return _uuid()


def save(
    db: Session, user: User, document_id: str, filename: str, size_bytes: int, page_count: int, chunk_count: int
) -> Document:
    doc = Document(
        id=document_id,
        user_id=user.id,
        filename=filename[:255],
        title=title_from_filename(filename),
        size_bytes=size_bytes,
        page_count=page_count,
        chunk_count=chunk_count,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def list_documents(db: Session, user: User) -> list[Document]:
    stmt = select(Document).where(Document.user_id == user.id).order_by(Document.created_at.desc())
    return list(db.scalars(stmt))


def get_document(db: Session, user: User, document_id: str) -> Document | None:
    stmt = select(Document).where(Document.id == document_id, Document.user_id == user.id)
    return db.scalars(stmt).first()


def delete_document(db: Session, doc: Document) -> None:
    remove_chunks(doc.id)
    db.delete(doc)
    db.commit()
