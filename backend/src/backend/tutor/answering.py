import logging

from ..rag.pipeline import GenerationFailed, SearchFailed, answer_question
from .schemas import Reply
from .understanding import found_answer

logger = logging.getLogger(__name__)


async def answer(question: str, user_id: int, search_papers: bool = False) -> Reply:
    try:
        result = await answer_question(question, user_id=user_id, search_papers=search_papers)
    except (SearchFailed, GenerationFailed):
        logger.exception("Answering a spoken question failed")
        return Reply(action="repeat", say="Sorry, I couldn't get an answer. Please ask me again.")

    if await found_answer(question, result["answer"]):
        return Reply(action="answer", question=question, say=result["answer"], **result)
    if search_papers:
        return Reply(action="repeat", say="I searched, but still couldn't find an answer. What else would you like to know?")
    return Reply(action="offer_search", question=question, say="I couldn't find an answer. Should I search for new papers?")
