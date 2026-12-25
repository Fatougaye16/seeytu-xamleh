import re
from functools import lru_cache

from transformers import pipeline


@lru_cache
def get_whisper():
    """Loaded on first use, so starting the server stays fast and light."""
    return pipeline("automatic-speech-recognition", model="openai/whisper-base.en")


def speech_to_text(audio: bytes) -> str:
    return get_whisper()(audio, return_timestamps=True)["text"].strip()


def text_to_say(text: str) -> str:
    """The answer without citations and Markdown, which sound wrong read aloud."""
    text = re.sub(r"\s*\[\d+(?:\s*,\s*\d+)*\]", "", text)  # [1], [1, 2]
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)  # [label](link)
    text = re.sub(r"^\s*(?:#+|[-*•])\s+", "", text, flags=re.MULTILINE)  # headings, bullets
    text = re.sub(r"(?<!\w)\*(\S[^*\n]*)\*(?!\w)", r"\1", re.sub(r"\*\*|`", "", text))  # bold, code, italics
    return re.sub(r"\n\s*\n", "\n", text).strip()
