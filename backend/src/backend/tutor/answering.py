import logging

from sqlalchemy.orm import Session

from ..core.auth.models.user import User
from ..core.chats.services import chat_service
from ..rag.pipeline import GenerationFailed, SearchFailed, answer_question
from .schemas import Reply
from .speech import text_to_say

logger = logging.getLogger(__name__)


async def answer(question: str, user_id: int, search_papers: bool = False) -> Reply:
    try:
        result = await answer_question(question, user_id=user_id, search_papers=search_papers)
    except (SearchFailed, GenerationFailed):
        logger.exception("Answering a spoken question failed")
        return Reply(action="repeat", say="Sorry, I couldn't get an answer. Please ask me again.")

    if result["found"]:
        text = result["answer"]
        return Reply(action="answer", question=question, say=text_to_say(text), answer=text, sources=result["sources"])
    if search_papers:
        return Reply(action="repeat", say="I searched, but still couldn't find an answer. What else would you like to know?")
    return Reply(action="offer_search", question=question, say="I couldn't find an answer. Should I search for new papers?")


def save_answer(db: Session, user: User, reply: Reply, chat_id: str | None) -> Reply:
    """Keep a spoken question and its answer in a chat, starting one if needed."""
    chat = chat_service.get_chat(db, user, chat_id) or chat_service.create_chat(db, user)
    chat_service.add_exchange(db, chat, reply.question, reply.answer, [s.model_dump() for s in reply.sources])
    return reply.model_copy(update={"chat_id": chat.id})
