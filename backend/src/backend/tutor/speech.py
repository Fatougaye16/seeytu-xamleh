from transformers import pipeline

whisper = pipeline("automatic-speech-recognition", model="openai/whisper-base.en")


def speech_to_text(audio: bytes) -> str:
    return whisper(audio, return_timestamps=True)["text"].strip()
