import os

# Must run before backend.rag.store is imported: tests never touch the on-disk vector store.
os.environ.setdefault("CHROMA_PATH", ":memory:")
os.environ.setdefault("SECRET_KEY", "test-secret")
