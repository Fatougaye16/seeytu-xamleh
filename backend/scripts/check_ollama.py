"""Send one real request through the app's generator to Ollama's cloud API and print the reply.

Run from backend/:  uv run python scripts/check_ollama.py
"""

import asyncio

from dotenv import load_dotenv

load_dotenv()

from backend.rag.generator import LLM_MODEL, generate_answer  # noqa: E402

CHUNKS = [
    {
        "id": "test-paper#0",
        "text": "Retrieval-augmented generation (RAG) combines a retriever that fetches relevant "
        "documents with a generator that conditions its answer on them.",
        "metadata": {"document_id": "test-paper", "title": "A Note on RAG", "published": "2024-01-01"},
    }
]


async def main() -> None:
    result = await generate_answer("What is retrieval-augmented generation?", CHUNKS)
    print(f"Model: {LLM_MODEL}\nReply: {result['answer']}")


asyncio.run(main())
