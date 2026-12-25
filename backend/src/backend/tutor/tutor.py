from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from ..core.auth.dependencies import require_user
from ..core.auth.models.user import User
from ..db.database import get_db
from .answering import answer, save_answer
from .schemas import Reply, TurnIn
from .speech import speech_to_text
from .understanding import understand

router = APIRouter(prefix="/api/voice", tags=["voice"])


@router.post("/transcribe")
def transcribe(audio: UploadFile = File(...), user: User = Depends(require_user)):
    return {"text": speech_to_text(audio.file.read())}


@router.post("/converse", response_model=Reply)
async def converse(body: TurnIn, db: Session = Depends(get_db), user: User = Depends(require_user)):
    turn = await understand(body.text, body.pending_question)

    if turn.action == "confirm":
        return Reply(action="confirm", question=turn.question, say=f"You're asking: {turn.question} Is that right?")
    if turn.action == "yes":
        reply = await answer(body.pending_question, user.id, search_papers=body.offered_search)
        return save_answer(db, user, reply, body.chat_id) if reply.action == "answer" else reply
    if turn.action == "no" and not body.offered_search:
        return Reply(action="repeat", say="Okay, what would you like to know?")
    if turn.action in ("no", "end"):
        return Reply(action="end", say="Okay, goodbye.")
    return Reply(action="repeat", say="Sorry, I didn't get that. What would you like to know?")
