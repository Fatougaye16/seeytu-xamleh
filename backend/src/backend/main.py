from dotenv import load_dotenv
load_dotenv()
from fastapi import FastAPI
from .core.auth.endpoints import user
from .core.chats.endpoints import chat  # importing registers the chat tables before create_all
from .core.documents.endpoints import document  # likewise for the documents table
from .websearch import api
from .tutor import tutor
from .db.database import SessionLocal, engine, Base
app = FastAPI()

Base.metadata.create_all(bind=engine)

from .rag.store import chroma_client, collection  # noqa: E402,F401  (shared instance)
app.include_router(user.router)
app.include_router(chat.router)
app.include_router(document.router)
app.include_router(tutor.router)
app.include_router(api.router, prefix="/api/websearch", tags=["websearch"])
