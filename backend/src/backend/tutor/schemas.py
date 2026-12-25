from typing import Literal

from pydantic import BaseModel, Field

from ..core.chats.schemas.chat import Source


class TurnIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    pending_question: str | None = None
    offered_search: bool = False
    chat_id: str | None = None


class Understanding(BaseModel):
    action: Literal["confirm", "yes", "no", "repeat", "end"]
    question: str | None = None


class Reply(BaseModel):
    action: Literal["confirm", "answer", "offer_search", "repeat", "end"]
    question: str | None = None
    say: str
    answer: str | None = None
    sources: list[Source] = []
    chat_id: str | None = None
