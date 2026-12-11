"""Single shared ChromaDB collection used by both ingestion and retrieval.

Stored on disk (backend/data/chroma by default) so uploaded documents and fetched papers survive
restarts, including dev auto-reload. Set CHROMA_PATH to move it, or CHROMA_PATH=:memory: for a
throwaway in-memory store (tests).
"""

import os
from pathlib import Path

import chromadb

BACKEND_DIR = Path(__file__).resolve().parents[3]
CHROMA_PATH = os.getenv("CHROMA_PATH") or str(BACKEND_DIR / "data" / "chroma")

if CHROMA_PATH == ":memory:":
    chroma_client = chromadb.EphemeralClient()
else:
    chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)

collection = chroma_client.get_or_create_collection("embeddings")
