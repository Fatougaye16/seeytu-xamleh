"""Voice conversation: what each spoken turn leads to. The LLM and the RAG call are stubbed."""

import pytest

from backend.tutor import answering, tutor
from backend.tutor.schemas import Understanding
from backend.tutor.speech import text_to_say
from tests.test_chats import SOURCES, client, signup  # noqa: F401  (client is a fixture)

QUESTION = "How does RAG work?"


@pytest.fixture
def say(client, monkeypatch):  # noqa: F811
    """Send one turn, with the model's reading of it (`action`) decided by the test."""
    auth = signup(client, "ada")
    state = {"found": True, "searched": None}

    async def fake_answer(question, search_papers=False, **_):
        state["searched"] = search_papers
        return {"answer": "It retrieves first [1].", "sources": SOURCES, "found": state["found"]}

    monkeypatch.setattr(answering, "answer_question", fake_answer)

    def send(action, question=None, **body):
        async def fake_understand(text, pending):
            return Understanding(action=action, question=question)

        monkeypatch.setattr(tutor, "understand", fake_understand)
        return client.post("/api/voice/converse", json={"text": "…", **body}, headers=auth).json()

    send.state, send.auth, send.client = state, auth, client
    return send


def test_requires_auth(client):  # noqa: F811
    assert client.post("/api/voice/converse", json={"text": "hi"}).status_code == 401


def test_question_is_confirmed_first(say):
    reply = say("confirm", QUESTION)
    assert (reply["action"], reply["question"]) == ("confirm", QUESTION)
    assert say.state["searched"] is None


def test_answers_are_saved_in_one_chat(say):
    first = say("yes", pending_question=QUESTION)
    second = say("yes", pending_question="And CRAG?", chat_id=first["chat_id"])
    assert first["say"] == "It retrieves first." and first["answer"] == "It retrieves first [1]."
    assert first["action"] == "answer" and first["chat_id"] == second["chat_id"]

    chat = say.client.get(f"/api/chats/{first['chat_id']}", headers=say.auth).json()
    assert chat["title"] == QUESTION
    assert [m["role"] for m in chat["messages"]] == ["user", "assistant"] * 2


def test_offers_to_search_when_nothing_is_found(say):
    say.state["found"] = False
    assert say("yes", pending_question=QUESTION)["action"] == "offer_search"
    assert say("yes", pending_question=QUESTION, offered_search=True)["action"] == "repeat"
    assert say.state["searched"] is True
    assert say.client.get("/api/chats", headers=say.auth).json() == []


def test_no_ends_only_after_an_offer(say):
    assert say("no", pending_question=QUESTION)["action"] == "repeat"
    assert say("no", pending_question=QUESTION, offered_search=True)["action"] == "end"


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("RAG retrieves [1][2] and *then* writes [1, 3].", "RAG retrieves and then writes."),
        ("## Steps\n\n- **Find** passages [1]\n* Use `top_k`", "Steps\nFind passages\nUse top_k"),
        ("1. First, see [the paper](https://x.y/z).", "1. First, see the paper."),
        ("It costs 3.5 and 2 * 3 * 4 is 24.", "It costs 3.5 and 2 * 3 * 4 is 24."),
    ],
)
def test_text_to_say(written, spoken):
    assert text_to_say(written) == spoken
