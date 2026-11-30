"""Turn fetched documents (from any provider) into chunks and store them in ChromaDB."""

from ..rag.store import collection
from .chunking import chunk_document


def save_to_chromadb(documents: list[dict]) -> int:
    """
    Chunk and upsert documents into the shared collection; returns the number of chunks stored.

    Chroma embeds the chunks with the collection's embedding function, so this is CPU-heavy:
    call it with asyncio.to_thread from async code.
    """
    chunks = [chunk for doc in documents for chunk in chunk_document(doc)]
    if not chunks:
        return 0
    collection.upsert(
        ids=[chunk["id"] for chunk in chunks],
        documents=[chunk["text"] for chunk in chunks],
        metadatas=[chunk["metadata"] for chunk in chunks],
    )
    return len(chunks)
