import logging

from ..rag.generator import ask_structured
from .prompts import UNDERSTAND_PROMPT
from .schemas import Understanding

logger = logging.getLogger(__name__)


async def understand(text: str, pending_question: str | None = None) -> Understanding:
    """Work out what the user meant. Anything unclear becomes "repeat", so we never search without a yes."""
    message = f"Pending question: {pending_question or 'none'}\nTranscript: {text}"
    try:
        turn = await ask_structured(Understanding, UNDERSTAND_PROMPT, message)
    except Exception:
        logger.exception("Understanding a spoken turn failed")
        return Understanding(action="repeat")

    needed = {"confirm": turn.question, "yes": pending_question, "no": pending_question}
    if turn.action in needed and not needed[turn.action]:
        return Understanding(action="repeat")
    return turn
