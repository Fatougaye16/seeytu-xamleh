import asyncio
import logging

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from ....db.database import get_db
from ...auth.dependencies import require_user
from ...auth.models.user import User
from ..models.document import Document
from ..schemas.document import DocumentOut
from ..services import document_service as service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/documents", tags=["documents"])


def _owned_document(document_id: str, db: Session, user: User) -> Document:
    doc = service.get_document(db, user, document_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return doc


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(require_user)
):
    """
    Upload a PDF. Its text is extracted, chunked and embedded before this returns, so the document
    can be asked about as soon as the response arrives. Nothing is stored if any step fails.
    """
    filename = (file.filename or "document.pdf").strip() or "document.pdf"
    data = await file.read(service.MAX_UPLOAD_BYTES + 1)

    try:
        text, pages = await asyncio.to_thread(service.prepare, filename, data)
    except service.UploadRejected as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc

    document_id = service.new_document_id()
    title = service.title_from_filename(filename)
    # On any failure, don't leave chunks behind that no document row points to.
    try:
        chunk_count = await asyncio.to_thread(service.embed, document_id, user.id, title, text)
    except Exception as exc:
        logger.exception("Embedding %s failed", filename)
        await asyncio.to_thread(service.remove_chunks, document_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                f"“{filename}” was read, but it couldn’t be indexed: the embedding model failed "
                f"({type(exc).__name__}). The first upload downloads that model (about 80 MB), "
                "so check your connection and try again."
            ),
        ) from exc
    try:
        return service.save(db, user, document_id, filename, len(data), len(pages), chunk_count)
    except Exception:
        await asyncio.to_thread(service.remove_chunks, document_id)
        raise


@router.get("", response_model=list[DocumentOut])
def list_documents(db: Session = Depends(get_db), user: User = Depends(require_user)):
    """Your uploaded documents, newest first."""
    return service.list_documents(db, user)


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: str, db: Session = Depends(get_db), user: User = Depends(require_user)):
    return _owned_document(document_id, db, user)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: str, db: Session = Depends(get_db), user: User = Depends(require_user)):
    """Delete the document and its embedded text. Answers that already cited it keep their quotes."""
    service.delete_document(db, _owned_document(document_id, db, user))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
