"""Checks whether an answer really answers the question, so callers can offer to search for papers."""

import logging

from pydantic import BaseModel

from .generator import ask_structured

logger = logging.getLogger(__name__)

FOUND_PROMPT = """Decide whether the answer gives the user real information about their question.
- found = true: it explains or answers the question, even briefly or only partly.
- found = false: it says the information is missing, not provided or not covered.

Examples (question | answer -> result):
How do solar panels work? | They turn sunlight into electricity using silicon cells [1]. -> {"found": true}
How do solar panels work? | The context does not explain solar panels. It is about wind farms [1]. -> {"found": false}"""


class Found(BaseModel):
    found: bool


async def found_answer(question: str, answer: str) -> bool:
    try:
        return (await ask_structured(Found, FOUND_PROMPT, f"Question: {question}\nAnswer: {answer}")).found
    except Exception:
        logger.exception("Checking an answer failed")
        return True
