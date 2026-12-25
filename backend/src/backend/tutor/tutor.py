import logging
from typing import Literal

import torch
from pydantic import BaseModel
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline
from datasets import load_dataset
from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from ..rag.generator import get_llm
from ..rag.pipeline import answer_question
from ..core.auth.dependencies import require_user
from ..core.auth.models.user import User

logger = logging.getLogger(__name__)
router = APIRouter()
device = "cuda:0" if torch.cuda.is_available() else "cpu"
torch_dtype = torch.float16 if torch.cuda.is_available() else torch.float32

model_id = "openai/whisper-base.en"

model = AutoModelForSpeechSeq2Seq.from_pretrained(
    model_id, torch_dtype=torch_dtype, low_cpu_mem_usage=True, use_safetensors=True
)
model.to(device)
processor = AutoProcessor.from_pretrained(model_id)

pipe = pipeline(
        "automatic-speech-recognition",
        model=model,
        tokenizer=processor.tokenizer,
        feature_extractor=processor.feature_extractor,
        torch_dtype=torch_dtype,
        device=device,
    )

@router.post("/api/voice/transcribe", status_code=status.HTTP_200_OK)
def transcribe(audio: UploadFile = File(...), user: User = Depends(require_user)):
    
    result = pipe(audio.file.read(), return_timestamps=True)
    return {"text": result["text"].strip()}


@router.post("/api/voice/converse")
def converse():
    print("test")



class Understanding(BaseModel):
    """What the user meant by one spoken turn."""

    action: Literal["confirm", "search", "repeat", "end"]
    question: str | None = None  # set only when action is "confirm"


UNDERSTAND_PROMPT = """You are the listening step of a voice assistant. You receive a speech transcript and decide
what the user meant. You NEVER answer the question yourself.

The transcript may contain filler words (um, like, so) and misheard words.
"Pending question" is a question we just read back to the user, asking "Is that right?". It may be "none".

Choose one action:
- "confirm": the user asked a question, named a topic, or corrected the pending question.
  Set "question" to one clear, complete question. Remove filler and fix obvious mishearings, but keep the
  user's meaning and add nothing new. For a correction, combine it with the pending question.
- "search": there is a pending question and the user agreed that it is right, without changing it.
- "repeat": the user rejected the pending question without saying what they meant, or there is no
  understandable question. A bare "yes" or "no" when the pending question is "none" is also "repeat".
- "end": the user wants to stop the conversation.

Set "question" to null unless the action is "confirm".

Examples:
Pending question: none
Transcript: um so like how do uh solar panels work
{"action": "confirm", "question": "How do solar panels work?"}

Pending question: none
Transcript: hello hello testing
{"action": "repeat", "question": null}

Pending question: none
Transcript: yeah sure
{"action": "repeat", "question": null}

Pending question: How do solar panels work?
Transcript: yeah that's it
{"action": "search", "question": null}

Pending question: How do solar panels work?
Transcript: no I meant wind turbines
{"action": "confirm", "question": "How do wind turbines work?"}

Pending question: How do solar panels work?
Transcript: no that's wrong
{"action": "repeat", "question": null}

Pending question: none
Transcript: okay that's all thanks
{"action": "end", "question": null}"""


async def _understand_question(text: str, pending_question: str | None = None) -> Understanding:
    """
    Work out what the user meant by `text`, the transcript of one spoken turn.

    `pending_question` is the question waiting for the user's yes or no, if there is one. Anything unclear,
    including a failed LLM call, becomes "repeat", so a question is never searched without a clear yes.
    """
    text = text.strip()
    if not text:
        return Understanding(action="repeat")

    # Same model as the answers, but without the slow "thinking" phase and as predictable as possible.
    llm = get_llm().model_copy(update={"reasoning": False, "temperature": 0})
    messages = [
        ("system", UNDERSTAND_PROMPT),
        ("human", f"Pending question: {pending_question or 'none'}\nTranscript: {text}"),
    ]
    try:
        result = await llm.with_structured_output(Understanding).ainvoke(messages)
    except Exception:
        logger.exception("Understanding a spoken turn failed")
        return Understanding(action="repeat")

    # Don't rely on the prompt alone for the rules that matter.
    if result.action == "confirm":
        question = (result.question or "").strip()
        return Understanding(action="confirm", question=question) if question else Understanding(action="repeat")
    if result.action == "search" and not pending_question:
        return Understanding(action="repeat")
    return Understanding(action=result.action)


def __retrive_information():
    """This function transcribes the users question and retrives info"""

def __read_to_user():
    """This function reads the retrieved info back to the user"""