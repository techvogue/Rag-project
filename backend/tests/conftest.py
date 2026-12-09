import os

os.environ.update({
    "ENVIRONMENT": "test",
    "JWT_SECRET": "test-secret-test-secret-test-secret-1234",
    "MONGO_URI": "mongodb://unused",
    "MONGO_DB": "test",
    "POSTGRES_URI": "postgresql://unused",
    "COHERE_API_KEY": "test",
    "ASSEMBLYAI_API_KEY": "test",
    "FRONTEND_URL": "http://localhost:5173",
    "RUN_WORKER": "false",
    "COOKIE_SECURE": "false",
    "COOKIE_SAMESITE": "lax",
    "SENTRY_DSN": "",
    "TRUSTED_PROXY_COUNT": "0",
})

import re
import uuid

import pytest
from beanie import init_beanie
from fastapi.testclient import TestClient
from pymongo import AsyncMongoClient

import app.database.db as db_module
import app.main as main_module
import app.services.document_pipeline_service as pipeline
import app.services.document_service as document_service
import app.services.job_service as job_service
import app.services.auth_service as auth_service
from app.models.document_model import DocumentModel
from app.models.qna_model import QADocument
from app.models.user_model import User

HEADERS = {"X-Requested-With": "insightflow", "Origin": "http://localhost:5173"}
PASSWORD = "correct-horse"
MONGO_TEST_URI = os.getenv("MONGO_TEST_URI", "")


@pytest.fixture
def files(monkeypatch):
    """In-memory replacement for the GridFS buckets."""
    store = {}

    async def write(bucket, name, data):
        store[name] = data

    async def read(bucket, name):
        return store.get(name)

    async def delete(bucket, name):
        store.pop(name, None)

    monkeypatch.setattr(job_service, "write_file", write)
    monkeypatch.setattr(job_service, "read_file", read)
    monkeypatch.setattr(job_service, "delete_file", delete)
    return store


@pytest.fixture
def indexes(monkeypatch):
    """Records the search index instead of calling Cohere."""
    store = {}

    async def add(doc_id, chunks, password=None):
        store[doc_id] = (chunks, password)

    async def remove(doc_id):
        store.pop(doc_id, None)

    async def exists(doc_id, encrypted):
        return doc_id in store

    async def summarize(text):
        return "summary of " + text

    async def split(text):
        return [text]

    monkeypatch.setattr(pipeline, "split_text_into_chunks", split)
    monkeypatch.setattr(pipeline, "add_document_embeddings", add)
    monkeypatch.setattr(pipeline, "index_exists", exists)
    monkeypatch.setattr(pipeline, "summarize_text", summarize)
    for module in (pipeline, document_service, job_service):
        monkeypatch.setattr(module, "delete_index", remove)
    return store


@pytest.fixture
def database(monkeypatch):
    """A fresh, empty database on a real MongoDB for each test; dropped afterwards."""
    if not MONGO_TEST_URI:
        # CI must run these tests, not quietly skip them
        (pytest.fail if os.getenv("CI") else pytest.skip)("Set MONGO_TEST_URI (e.g. mongodb://localhost:27017) to run database tests")
    name = f"insightflow_test_{uuid.uuid4().hex[:12]}"
    monkeypatch.setenv("MONGO_DB", name)
    # Connects lazily, inside the app's event loop
    client = AsyncMongoClient(MONGO_TEST_URI, serverSelectionTimeoutMS=5000)

    async def connect():
        db_module.db_client = client
        await init_beanie(client[name], document_models=[User, DocumentModel, QADocument])
        await db_module.create_indexes(client[name])

    async def disconnect():
        await client.drop_database(name)
        await client.close()
        db_module.db_client = None

    monkeypatch.setattr(main_module, "connect_to_mongo", connect)
    monkeypatch.setattr(main_module, "disconnect_from_mongo", disconnect)
    # API tests replace the search index (see `indexes`); test_pg_store.py uses a real Postgres

    async def no_postgres(*args):
        pass

    for function in ("connect_to_postgres", "disconnect_from_postgres", "ping_postgres"):
        monkeypatch.setattr(main_module, function, no_postgres)
    return client[name]


@pytest.fixture
def client(database, files, indexes):
    with TestClient(main_module.app, headers=HEADERS) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def mail(monkeypatch):
    """Emails the app would send, newest last: dicts with to, subject, text and token."""
    sent = []

    async def send(to, subject, text):
        token = re.search(r"#token=([\w-]+)", text)
        sent.append({"to": to, "subject": subject, "text": text, "token": token and token.group(1)})

    monkeypatch.setattr(auth_service, "send_email", send)
    return sent


def last_token(mail, email, subject_word):
    for message in reversed(mail):
        if message["to"] == email.lower() and subject_word in message["subject"]:
            return message["token"]
    raise AssertionError(f"No '{subject_word}' email to {email}")


@pytest.fixture
def signup(client, mail):
    def _signup(email, verify=True):
        """Returns a logged-in browser; each one has its own cookies. Confirms the
        email through the link in the email, unless verify=False."""
        browser = TestClient(main_module.app, headers=HEADERS)
        browser.portal = client.portal
        response = browser.post("/api/signup", json={"name": "Test", "email": email, "password": PASSWORD})
        assert response.status_code == 200, response.text
        if verify:
            token = last_token(mail, email, "Confirm")
            assert browser.post("/api/verify-email", json={"token": token}).status_code == 200
        return browser
    return _signup


@pytest.fixture
def run_jobs(client):
    async def _run():
        while job := await job_service._claim("test-worker"):
            await job_service.run_job(job, "test-worker")

    return lambda: client.portal.call(_run)
