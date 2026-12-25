from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class ChatCreate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    document_id: str | None = None

class ChatUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)

class MessageCreate(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    top_k: int = Field(default=5, ge=1, le=20)
    document_id: str | None = Field(default=None, description="Answer only from this uploaded document")
    search_papers: bool = Field(default=False, description="Fetch new papers before answering")

class Source(BaseModel):
    """A cited source (paper or uploaded document). `number` matches the [n] markers in the answer."""

    model_config = ConfigDict(extra="allow")

    number: int
    document_id: str
    title: str | None = None
    authors: str | None = None
    published: str | None = None
    doi: str | None = None
    url: str | None = None
    content_type: str | None = None
    source: str | None = None
    passage: str | None = None

class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    role: Literal["user", "assistant"]
    content: str
    sources: list[Source] | None = None
    duration_ms: int | None = None
    created_at: datetime


class ChatSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    document_id: str | None = None
    created_at: datetime
    updated_at: datetime


class ChatDetail(ChatSummary):
    messages: list[MessageOut]


class ExchangeOut(BaseModel):
    """What sending a question returns: the stored question and answer, plus the updated chat."""

    chat: ChatSummary
    question: MessageOut
    answer: MessageOut
    offer_search: bool = False
