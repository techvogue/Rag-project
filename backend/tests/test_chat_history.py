import asyncio
from datetime import datetime, timedelta, timezone

import pytest

import app.handlers.qna_handler as qna_handler
from app.models.document_model import DocumentModel
from app.models.user_model import User
from app.utils.encrypt_content import encrypt_content

DOC_PASSWORD = "document-password"


@pytest.fixture
def slow_llm(monkeypatch):
    async def stream(question, document_id, history, password):
        # Gives way to the other request between chunks, so two answers overlap
        for part in ("answer to ", question):
            await asyncio.sleep(0.01)
            yield part
    monkeypatch.setattr(qna_handler, "stream_answer", stream)


def ready_document(browser, run_jobs, confidential=False):
    form = {"alias": "doc", "is_confidential": "yes" if confidential else "no"}
    if confidential:
        form["password"] = DOC_PASSWORD
    doc_id = browser.post("/api/file", data=form, files={"file": ("a.txt", b"some text")}).json()["id"]
    run_jobs()
    return doc_id


def unlock(browser, doc_id):
    response = browser.post(f"/api/documents/{doc_id}/unlock", json={"password": DOC_PASSWORD})
    assert response.status_code == 200, response.text
    return {"X-Unlock-Token": response.json()["unlock_token"]}


def history(browser, doc_id, headers=None, path="qnaAll", extra=""):
    response = browser.get(f"/api/{path}?document_id={doc_id}{extra}", headers=headers or {})
    assert response.status_code == 200, response.text
    return [item["question"] for item in response.json()]


@pytest.mark.parametrize("confidential", [False, True])
def test_answers_saved_at_the_same_time_are_both_kept(client, signup, run_jobs, slow_llm, confidential):
    browser = signup("a@example.com")
    doc_id = ready_document(browser, run_jobs, confidential)
    password = DOC_PASSWORD if confidential else None

    async def ask_twice():
        document = await DocumentModel.get(doc_id)
        user = await User.find_one({"email": "a@example.com"})

        async def ask(question):
            return "".join([c async for c in qna_handler.process_qa_stream(document, question, user, password)])

        return await asyncio.gather(ask("first"), ask("second"))

    assert client.portal.call(ask_twice) == ["answer to first", "answer to second"]
    headers = unlock(browser, doc_id) if confidential else None
    assert sorted(history(browser, doc_id, headers)) == ["first", "second"]


def test_long_chats_keep_working(client, signup, run_jobs, database):
    browser = signup("a@example.com")
    doc_id = ready_document(browser, run_jobs)
    start = datetime.now(timezone.utc) - timedelta(days=1)
    messages = [
        {"document_id": doc_id, "created_at": start + timedelta(seconds=i), "timestamp": start + timedelta(seconds=i),
         "question": f"q{i}", "answer": "an answer", "used_fallback": False, "sources": None}
        for i in range(520)
    ]
    # More than the 500 the API returns at once
    client.portal.call(database["chat_messages"].insert_many, messages)

    everything = history(browser, doc_id)
    assert len(everything) == 500 and everything[0] == "q20" and everything[-1] == "q519"
    assert history(browser, doc_id, extra="&limit=2") == ["q518", "q519"]
    assert history(browser, doc_id, path="qnaInitial") == ["q519", "q518", "q517"]
    assert browser.get(f"/api/qnaAll?document_id={doc_id}&limit=501").status_code == 422


def test_old_plain_chats_are_moved(client, signup, run_jobs, database):
    browser = signup("a@example.com")
    doc_id = ready_document(browser, run_jobs)
    old = [{"question": f"old{i}", "answer": "a", "timestamp": datetime(2024, 1, 1 + i), "used_fallback": False}
           for i in range(3)]
    client.portal.call(database["qa_pairs"].insert_one, {"document_id": doc_id, "total_qas": 3, "qas": old})

    assert history(browser, doc_id) == ["old0", "old1", "old2"]
    assert history(browser, doc_id) == ["old0", "old1", "old2"]  # Moved once, not twice
    assert client.portal.call(database["qa_pairs"].count_documents, {}) == 0
    assert client.portal.call(database["chat_messages"].count_documents, {}) == 3


def test_old_encrypted_chats_are_moved_on_unlock(client, signup, run_jobs, database):
    browser = signup("a@example.com")
    doc_id = ready_document(browser, run_jobs, confidential=True)
    old = [{"question": f"old{i}", "answer": "a", "timestamp": f"2024-01-0{i + 1}T00:00:00Z", "used_fallback": False}
           for i in range(2)]

    async def store_old_chat():
        import json
        blob = await encrypt_content(json.dumps(old), DOC_PASSWORD)
        await database["qa_pairs"].insert_one({"document_id": doc_id, "total_qas": 2, "qas": [], "encrypted_qas": blob})

    client.portal.call(store_old_chat)
    headers = unlock(browser, doc_id)
    assert client.portal.call(database["qa_pairs"].count_documents, {}) == 0
    stored = client.portal.call(lambda: database["chat_messages"].find({}).to_list())
    assert len(stored) == 2 and all(m["data"].startswith("c1:") and "old0" not in str(m) for m in stored)
    assert history(browser, doc_id, headers) == ["old0", "old1"]


def test_encrypted_messages_cannot_be_moved_to_another_document(client, signup, run_jobs, database, slow_llm):
    browser = signup("a@example.com")
    first = ready_document(browser, run_jobs, confidential=True)
    second = ready_document(browser, run_jobs, confidential=True)
    headers = unlock(browser, first)
    browser.post("/api/ask", json={"document_id": first, "question": "secret"}, headers=headers)

    # Same password on both documents, but the message is tied to the first one
    client.portal.call(database["chat_messages"].update_many, {}, {"$set": {"document_id": second}})
    response = browser.get(f"/api/qnaAll?document_id={second}", headers=unlock(browser, second))
    assert response.status_code == 403
