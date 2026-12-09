"""Search index of normal documents on a real Postgres with pgvector (fake embeddings)."""
import asyncio
import os
import uuid

import pytest

from app.vectorstore import pg_store, search_index

POSTGRES_TEST_URI = os.getenv("POSTGRES_TEST_URI", "")
CHUNKS = ["cats purr softly", "rockets reach orbit", "bread needs yeast"]


@pytest.fixture
def pg(monkeypatch):
    """Runs a coroutine function with a connected Postgres; GridFS is an in-memory dict."""
    if not POSTGRES_TEST_URI:
        (pytest.fail if os.getenv("CI") else pytest.skip)(
            "Set POSTGRES_TEST_URI (e.g. postgresql://postgres:postgres@localhost:5432/postgres)"
        )
    from langchain_core.embeddings import DeterministicFakeEmbedding

    monkeypatch.setattr(search_index, "embeddings", DeterministicFakeEmbedding(size=8))
    files = {}

    async def write(bucket, name, data):
        files[name] = data

    async def read(bucket, name):
        return files.get(name)

    async def exists(bucket, name):
        return name in files

    async def delete(bucket, name, keep_id=None):
        files.pop(name, None)

    async def version(bucket, name):
        return hash(files[name]) if name in files else None

    monkeypatch.setattr(search_index, "write_file", write)
    monkeypatch.setattr(search_index, "read_file", read)
    monkeypatch.setattr(search_index, "file_exists", exists)
    monkeypatch.setattr(search_index, "delete_file", delete)
    monkeypatch.setattr(search_index, "file_version", version)
    monkeypatch.setattr(search_index, "_cache", type(search_index._cache)())

    def run(test):
        async def main():
            await pg_store.connect_to_postgres(POSTGRES_TEST_URI)
            try:
                return await test()
            finally:
                await pg_store.disconnect_from_postgres()
        return asyncio.run(main())

    run.files = files
    return run


def doc_id():
    return uuid.uuid4().hex


def test_search_combines_meaning_and_keywords(pg):
    a, b = doc_id(), doc_id()

    async def test():
        await search_index.add_document_embeddings(a, CHUNKS)
        await search_index.add_document_embeddings(b, ["rockets from another document"])
        assert await search_index.index_exists(a, False)
        results = await search_index.search_document(a, "rockets orbit", 5)
        # The only keyword match always ranks first; other documents never appear
        assert results[0]["text"] == "rockets reach orbit"
        assert {r["text"] for r in results} == set(CHUNKS)
        assert len(await search_index.search_document(a, "rockets", 2)) == 2
        for d in (a, b):
            await search_index.delete_index(d)

    pg(test)


def test_reindexing_replaces_and_delete_removes(pg):
    a = doc_id()

    async def test():
        await search_index.add_document_embeddings(a, CHUNKS)
        await search_index.add_document_embeddings(a, ["only this now"])
        assert [r["text"] for r in await search_index.search_document(a, "anything", 5)] == ["only this now"]
        await search_index.delete_index(a)
        assert not await search_index.index_exists(a, False)
        assert await search_index.search_document(a, "anything", 5) == []

    pg(test)


def test_old_gridfs_index_moves_to_postgres(pg):
    import numpy as np

    a = doc_id()
    vectors = np.asarray(search_index.embeddings.embed_documents(CHUNKS), dtype=np.float32)
    pg.files[f"{a}.json"] = search_index._encode(CHUNKS, vectors).encode()

    async def test():
        assert await search_index.index_exists(a, False)  # moved, without calling Cohere
        assert f"{a}.json" not in pg.files
        results = await search_index.search_document(a, "bread yeast", 5)
        assert results[0]["text"] == "bread needs yeast"
        await search_index.delete_index(a)

    pg(test)


def test_confidential_documents_stay_out_of_postgres(pg):
    a = doc_id()

    async def test():
        await search_index.add_document_embeddings(a, CHUNKS, password="secret-pass")
        assert not await pg_store.has_chunks(a)
        assert f"{a}.enc" in pg.files and b"rockets" not in pg.files[f"{a}.enc"]
        results = await search_index.search_document(a, "rockets orbit", 5, password="secret-pass")
        assert {r["text"] for r in results} == set(CHUNKS)
        await search_index.delete_index(a)
        assert f"{a}.enc" not in pg.files

    pg(test)


def test_schema_setup_is_safe_to_repeat(pg):
    async def test():
        # A second process starting up runs the same setup, which must not fail
        await pg_store.connect_to_postgres(POSTGRES_TEST_URI)
        await pg_store.ping()

    pg(test)
