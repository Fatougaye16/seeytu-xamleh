import logging

from ..rag.generator import get_llm
from .prompts import FOUND_PROMPT, UNDERSTAND_PROMPT
from .schemas import Found, Understanding

logger = logging.getLogger(__name__)


async def _ask_llm(schema, prompt: str, text: str):
    llm = get_llm().model_copy(update={"reasoning": False, "temperature": 0})
    return await llm.with_structured_output(schema).ainvoke([("system", prompt), ("human", text)])


async def understand(text: str, pending_question: str | None = None) -> Understanding:
    """Work out what the user meant. Anything unclear becomes "repeat", so we never search without a yes."""
    message = f"Pending question: {pending_question or 'none'}\nTranscript: {text}"
    try:
        turn = await _ask_llm(Understanding, UNDERSTAND_PROMPT, message)
    except Exception:
        logger.exception("Understanding a spoken turn failed")
        return Understanding(action="repeat")

    needed = {"confirm": turn.question, "yes": pending_question, "no": pending_question}
    if turn.action in needed and not needed[turn.action]:
        return Understanding(action="repeat")
    return turn


async def found_answer(question: str, answer: str) -> bool:
    try:
        return (await _ask_llm(Found, FOUND_PROMPT, f"Question: {question}\nAnswer: {answer}")).found
    except Exception:
        logger.exception("Checking an answer failed")
        return True
