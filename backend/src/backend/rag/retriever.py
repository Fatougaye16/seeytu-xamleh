from . import store

UPLOAD_SOURCE = "upload"


def visibility_filter(user_id: int | None = None, document_id: str | None = None) -> dict:
    """
    Chroma `where` clause for what a question may draw on.

    - document_id: only that document (the caller has already checked the user owns it).
    - user_id: every fetched paper, plus that user's own uploads.
    - neither: fetched papers only. Uploads are never visible to other users or to anonymous calls.
    """
    if document_id:
        return {"document_id": document_id}
    papers = {"source": {"$ne": UPLOAD_SOURCE}}
    if user_id is None:
        return papers
    return {"$or": [papers, {"owner_id": user_id}]}


def retrieve_info_from_chromadb(query: str, top_k: int = 5, where: dict | None = None) -> list[dict]:
    """
    Retrieve the chunks most similar to `query`, optionally restricted by a Chroma `where` filter.

    Returns [{"id", "text", "metadata", "distance"}], most similar first (lower distance = closer).
    """
    collection = store.collection
    if collection.count() == 0:
        return []

    results = collection.query(
        query_texts=[query],
        n_results=min(top_k, collection.count()),
        where=where,
    )

    return [
        {
            "id": results["ids"][0][i],
            "text": results["documents"][0][i],
            "metadata": results["metadatas"][0][i],
            "distance": results["distances"][0][i],
        }
        for i in range(len(results["ids"][0]))
    ]
