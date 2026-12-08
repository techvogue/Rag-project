import pytest

import app.handlers.qna_handler as qna_handler
import app.services.job_service as job_service
from app.utils.errors import ProcessingError

SECRET = b"the launch code is 1234"
DOC_PASSWORD = "document-password"


def upload(browser, confidential=False, name="a.txt", data=SECRET):
    form = {"alias": "doc", "is_confidential": "yes" if confidential else "no"}
    if confidential:
        form["password"] = DOC_PASSWORD
    return browser.post("/api/file", data=form, files={"file": (name, data)})


@pytest.fixture
def fake_llm(monkeypatch):
    async def stream(question, document_id, history, password):
        yield "para one\n\n"
        yield "para two"
    monkeypatch.setattr(qna_handler, "stream_answer", stream)


def ask(browser, doc_id, token=None):
    headers = {"X-Unlock-Token": token} if token else {}
    return browser.post("/api/ask", json={"document_id": doc_id, "question": "q"}, headers=headers)


def test_upload_process_and_ask(signup, run_jobs, fake_llm):
    browser = signup("a@example.com")
    response = upload(browser)
    assert response.status_code == 202 and response.json()["status"] == "queued"
    doc_id = response.json()["id"]
    assert ask(browser, doc_id).status_code == 409

    run_jobs()
    document = browser.get(f"/api/documents/{doc_id}").json()
    assert document["status"] == "ready" and document["transcription"] == SECRET.decode()
    assert ask(browser, doc_id).text == "para one\n\npara two"
    assert ask(browser, doc_id).status_code == 200
    chats = browser.get(f"/api/qnaAll?document_id={doc_id}").json()
    assert [q["answer"] for q in chats] == ["para one\n\npara two"] * 2
    assert browser.get("/api/profile").json()["total_qna"] == 2


def test_other_users_see_nothing(signup, run_jobs, fake_llm):
    owner, other = signup("a@example.com"), signup("b@example.com")
    doc_id = upload(owner).json()["id"]
    run_jobs()
    assert owner.get(f"/api/documents/{doc_id}").status_code == 200
    assert other.get(f"/api/documents/{doc_id}").status_code == 404
    assert other.get(f"/api/qnaAll?document_id={doc_id}").status_code == 404
    assert other.get(f"/api/qnaInitial?document_id={doc_id}").status_code == 404
    assert other.post(f"/api/documents/{doc_id}/unlock", json={"password": "x"}).status_code == 404
    assert other.delete(f"/api/documents/{doc_id}").status_code == 404
    assert ask(other, doc_id).status_code == 404
    assert other.get("/api/documents").json() == []


def test_confidential_document_is_encrypted_and_locked(
    client, signup, run_jobs, fake_llm, database, indexes, files
):
    browser = signup("a@example.com")
    doc_id = upload(browser, confidential=True).json()["id"]
    assert files and all(SECRET not in data for data in files.values())  # waiting upload
    run_jobs()
    assert files == {} and client.portal.call(database["jobs"].count_documents, {}) == 0

    stored = client.portal.call(database["documents"].find_one)
    assert stored["transcription"].startswith("v2:") and stored["summary"].startswith("v2:")
    assert SECRET.decode() not in str(stored)
    assert indexes[doc_id][1] == DOC_PASSWORD

    listed = browser.get(f"/api/documents/{doc_id}").json()
    assert listed["transcription"] is None and listed["summary"] is None
    assert ask(browser, doc_id).status_code == 403
    assert browser.get(f"/api/qnaAll?document_id={doc_id}").status_code == 403

    unlock = f"/api/documents/{doc_id}/unlock"
    assert browser.post(unlock, json={"password": "wrong-password"}).status_code == 403
    opened = browser.post(unlock, json={"password": DOC_PASSWORD}).json()
    assert opened["transcription"] == SECRET.decode()
    assert opened["summary"] == "summary of " + SECRET.decode()

    token = opened["unlock_token"]
    assert ask(browser, doc_id, token).status_code == 200
    assert ask(browser, doc_id, token).status_code == 200
    stored_chat = client.portal.call(database["chat_messages"].find_one)
    assert stored_chat["data"].startswith("c1:") and "para one" not in str(stored_chat)
    chats = browser.get(f"/api/qnaAll?document_id={doc_id}", headers={"X-Unlock-Token": token}).json()
    assert len(chats) == 2


def test_unlock_attempts_are_limited(signup, run_jobs):
    browser = signup("a@example.com")
    doc_id = upload(browser, confidential=True).json()["id"]
    run_jobs()
    codes = [
        browser.post(f"/api/documents/{doc_id}/unlock", json={"password": "wrong-password"}).status_code
        for _ in range(11)
    ]
    assert codes[0] == 403 and codes[-1] == 429


def test_failed_answers_are_reported_and_not_saved(signup, run_jobs, monkeypatch):
    async def broken(*args):
        yield "partial"
        raise RuntimeError("provider down")
    monkeypatch.setattr(qna_handler, "stream_answer", broken)
    browser = signup("a@example.com")
    doc_id = upload(browser).json()["id"]
    run_jobs()
    assert "Sorry" in ask(browser, doc_id).text
    assert browser.get(f"/api/qnaAll?document_id={doc_id}").json() == []


@pytest.mark.parametrize("name", ["a.doc", "a.xlsx", "a.exe", "noextension"])
def test_unsupported_files_are_rejected(signup, name):
    assert upload(signup("a@example.com"), name=name).status_code == 400


def test_empty_document_fails_with_a_message(signup, run_jobs):
    browser = signup("a@example.com")
    doc_id = upload(browser, data=b"   ").json()["id"]
    run_jobs()
    document = browser.get(f"/api/documents/{doc_id}").json()
    assert document["status"] == "failed" and "No readable text" in document["error"]


@pytest.mark.parametrize("link", ["http://127.0.0.1/a.mp3", "http://169.254.169.254/x", "http://a.com:8000/x"])
def test_internal_links_are_rejected(signup, link):
    body = {"alias": "a", "is_confidential": "no", "filelink": link}
    assert signup("a@example.com").post("/api/link", json=body).status_code == 400


def test_delete_removes_everything(client, signup, run_jobs, fake_llm, database, indexes):
    browser = signup("a@example.com")
    doc_id = upload(browser).json()["id"]
    run_jobs()
    ask(browser, doc_id)
    assert browser.delete(f"/api/documents/{doc_id}").status_code == 200
    assert client.portal.call(database["documents"].count_documents, {}) == 0
    assert client.portal.call(database["chat_messages"].count_documents, {}) == 0
    assert indexes == {}


def test_temporary_errors_are_retried_then_fail(client, signup, monkeypatch, database):
    async def broken(*args):
        raise RuntimeError("network")
    monkeypatch.setattr(job_service, "process_text", broken)
    browser = signup("a@example.com")
    doc_id = upload(browser).json()["id"]

    async def attempt():
        # Skip the waiting time between attempts
        await database["jobs"].update_one({}, {"$set": {"run_after": job_service._now().replace(year=2000)}})
        await job_service.run_job(await job_service._claim("w"), "w")

    statuses = []
    for _ in range(3):
        client.portal.call(attempt)
        statuses.append(browser.get(f"/api/documents/{doc_id}").json()["status"])
    assert statuses == ["queued", "queued", "failed"]


def test_job_of_a_crashed_worker_is_taken_over(client, signup, database, run_jobs):
    browser = signup("a@example.com")
    doc_id = upload(browser).json()["id"]

    async def crash():
        await job_service._claim("dead-worker")
        assert await job_service._claim("other") is None  # still leased
        await database["jobs"].update_one({}, {"$set": {"lease_until": job_service._now().replace(year=2000)}})

    client.portal.call(crash)
    run_jobs()
    assert browser.get(f"/api/documents/{doc_id}").json()["status"] == "ready"


def test_permanent_errors_are_not_retried(signup, monkeypatch, run_jobs):
    async def bad(*args):
        raise ProcessingError("bad file")
    monkeypatch.setattr(job_service, "process_text", bad)
    browser = signup("a@example.com")
    doc_id = upload(browser).json()["id"]
    run_jobs()
    assert browser.get(f"/api/documents/{doc_id}").json()["error"] == "bad file"
