"""Answer generation: turn retrieved chunks into a grounded, cited answer with the LLM."""

import os

from langchain_ollama import ChatOllama

OLLAMA_CLOUD_URL = "https://ollama.com"
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL",)

SYSTEM_PROMPT = """You are a research assistant that answers questions using documents: scientific papers, or
documents the user uploaded.

Rules:
- Answer ONLY from the numbered context excerpts provided. Do not use outside knowledge.
- Cite the sources you use inline with their number in square brackets, e.g. [1] or [2][3].
- If the context does not contain enough information to answer, say so clearly instead of guessing.
- Be concise and precise. Answer in the same language as the question."""

_llm = None

def get_llm():
    """Create the chat model on first use, so importing this module never contacts the LLM server."""
    global _llm
    if _llm is None:
        headers = {}
        if OLLAMA_BASE_URL == OLLAMA_CLOUD_URL:
            api_key = os.getenv("OLLAMA_API_KEY")
            if not api_key:
                raise RuntimeError("OLLAMA_API_KEY is not set; add it to backend/.env")
            headers["Authorization"] = f"Bearer {api_key}"
        _llm = ChatOllama(
            model=LLM_MODEL,
            base_url=OLLAMA_BASE_URL,
            client_kwargs={"headers": headers},
            temperature=0.2,
        )
    return _llm

async def ask_structured(schema, prompt: str, text: str):
    """A quick, predictable call that returns a `schema` object instead of free text."""
    llm = get_llm().model_copy(update={"reasoning": False, "temperature": 0})
    return await llm.with_structured_output(schema).ainvoke([("system", prompt), ("human", text)])

def _group_by_document(chunks: list[dict]) -> list[dict]:
    """Group chunks by document so each source gets one citation number, in retrieval order."""
    sources: dict[str, dict] = {}
    for chunk in chunks:
        meta = chunk.get("metadata") or {}
        doc_id = meta.get("document_id") or chunk["id"].split("#")[0]
        if doc_id not in sources:
            sources[doc_id] = {
                "number": len(sources) + 1,
                "document_id": doc_id,
                "title": meta.get("title"),
                "authors": meta.get("authors"),
                "published": meta.get("published"),
                "doi": meta.get("doi"),
                "url": meta.get("landing_page_url") or meta.get("pdf_url"),
                "content_type": meta.get("content_type"),  # "full_text" | "abstract"
                "source": meta.get("source"),  # "openalex" | "arxiv" | "upload"
                "excerpts": [],
            }
        sources[doc_id]["excerpts"].append(chunk["text"])
    return list(sources.values())

def _build_context(sources: list[dict]) -> str:
    blocks = []
    for s in sources:
        header = f"[{s['number']}] {s['title'] or 'Untitled'}"
        if s["published"]:
            header += f" ({s['published'][:4]})"
        excerpts = "\n...\n".join(s["excerpts"])
        blocks.append(f"{header}\n{excerpts}")
    return "\n\n---\n\n".join(blocks)

async def generate_answer(question: str, chunks: list[dict]) -> dict:
    """
    Generate an answer to `question` grounded in the retrieved `chunks`.

    Returns {"answer": str, "sources": [...]}; the source numbers match the [n] citations in the answer.
    """
    if not chunks:
        return {
            "answer": "I couldn't find anything relevant in your sources to answer this question.",
            "sources": [],
        }

    sources = _group_by_document(chunks)
    messages = [
        ("system", SYSTEM_PROMPT),
        ("human", f"Context:\n\n{_build_context(sources)}\n\nQuestion: {question}"),
    ]
    response = await get_llm().ainvoke(messages)

    return {
        "answer": response.content,
        "sources": [
            {**{k: v for k, v in s.items() if k != "excerpts"}, "passage": s["excerpts"][0]}
            for s in sources
        ],
    }
