"""The in-memory search index cache: reuse, freshness, passwords and memory limits."""
import asyncio

import pytest

from app.vectorstore import faiss_index


@pytest.fixture
def index(monkeypatch):
    """Fake stored indexes; counts how often an index is built."""
    state = {"versions": {}, "builds": 0}

    async def version(bucket, name):
        return state["versions"].get(name)

    async def read(bucket, name):
        return b"stored" if name in state["versions"] else None

    async def decrypt(content, password):
        if password != "right":
            raise ValueError("wrong password")
        return content

    def build(content):
        state["builds"] += 1
        return object(), object()

    monkeypatch.setattr(faiss_index, "file_version", version)
    monkeypatch.setattr(faiss_index, "read_file", read)
    monkeypatch.setattr(faiss_index, "decrypt_content", decrypt)
    monkeypatch.setattr(faiss_index, "_build", build)
    monkeypatch.setattr(faiss_index, "_hybrid_search", lambda *a: [{"text": "hit", "distance": 1.0}])
    monkeypatch.setattr(faiss_index, "_cache", type(faiss_index._cache)())
    return state


def search(doc_id, password=None, query="question"):
    return asyncio.run(faiss_index.search_faiss_by_document(doc_id, query, 5, password))


def test_second_question_does_not_rebuild(index):
    index["versions"]["a.json"] = 1
    assert search("a") == [{"text": "hit", "distance": 1.0}]
    search("a")
    assert index["builds"] == 1


def test_rewritten_index_is_rebuilt(index):
    index["versions"]["a.json"] = 1
    search("a")
    index["versions"]["a.json"] = 2  # re-processed, possibly by another process
    search("a")
    assert index["builds"] == 2


def test_delete_clears_the_cache(index, monkeypatch):
    async def no_op(bucket, name):
        pass

    monkeypatch.setattr(faiss_index, "delete_file", no_op)
    index["versions"]["a.json"] = 1
    search("a")
    asyncio.run(faiss_index.delete_index("a"))
    assert "a" not in faiss_index._cache


def test_confidential_index_needs_the_right_password(index):
    index["versions"]["a.enc"] = 1
    search("a", "right")
    with pytest.raises(ValueError):
        search("a", "wrong")  # never served from the cache
    search("a", "right")
    assert index["builds"] == 1


def test_memory_cap_is_respected(index, monkeypatch):
    monkeypatch.setattr(faiss_index, "SEARCH_CACHE_SIZE", 2)
    for doc in "abc":
        index["versions"][f"{doc}.json"] = 1
        search(doc)
    assert list(faiss_index._cache) == ["b", "c"]  # least recently used dropped


def test_idle_entries_expire(index, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(faiss_index.time, "monotonic", lambda: clock[0])
    index["versions"]["a.json"] = 1
    search("a")
    clock[0] += faiss_index.SEARCH_CACHE_IDLE_SECONDS + 1
    search("a")
    assert index["builds"] == 2


def test_cache_can_be_turned_off(index, monkeypatch):
    monkeypatch.setattr(faiss_index, "SEARCH_CACHE_SIZE", 0)
    index["versions"]["a.json"] = 1
    search("a")
    search("a")
    assert index["builds"] == 2


def test_real_index_is_built_once_and_searched(monkeypatch):
    """Runs real FAISS and BM25 (with fake embeddings), so CI checks the actual search code."""
    import base64
    import json

    faiss = pytest.importorskip("faiss")
    if not getattr(faiss, "__file__", None):
        pytest.skip("faiss is stubbed in this environment")
    import numpy as np
    from langchain_core.embeddings import DeterministicFakeEmbedding

    fake = DeterministicFakeEmbedding(size=8)
    monkeypatch.setattr(faiss_index, "embeddings", fake)
    chunks = ["cats purr softly", "rockets reach orbit", "bread needs yeast"]
    vectors = np.asarray(fake.embed_documents(chunks), dtype=np.float32)
    stored = json.dumps({
        "chunks": chunks,
        "shape": list(vectors.shape),
        "vectors": base64.b64encode(vectors.tobytes()).decode("ascii"),
    }).encode()

    async def version(bucket, name):
        return 1

    async def read(bucket, name):
        return stored

    builds = []
    real_build = faiss_index._build
    monkeypatch.setattr(faiss_index, "_build", lambda content: builds.append(1) or real_build(content))
    monkeypatch.setattr(faiss_index, "file_version", version)
    monkeypatch.setattr(faiss_index, "read_file", read)
    monkeypatch.setattr(faiss_index, "_cache", type(faiss_index._cache)())

    for _ in range(2):
        results = search("real", query="rockets")
        assert {r["text"] for r in results} == set(chunks)
        assert all(r["distance"] > 0 for r in results)
    assert len(builds) == 1
