from functools import lru_cache

from transformers import pipeline


@lru_cache
def get_whisper():
    """Loaded on first use, so starting the server stays fast and light."""
    return pipeline("automatic-speech-recognition", model="openai/whisper-base.en")


def speech_to_text(audio: bytes) -> str:
    return get_whisper()(audio, return_timestamps=True)["text"].strip()
