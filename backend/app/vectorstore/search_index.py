"""Search indexes for documents.

Normal documents: chunks and vectors in Postgres with pgvector (see pg_store).
Confidential documents: one encrypted JSON file per document in MongoDB GridFS,
decrypted with the document password and searched in memory with FAISS + BM25.
Both paths combine search by meaning and by keywords with Reciprocal Rank Fusion.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, List, Optional

import numpy as np
from dotenv import load_dotenv
from fastapi.concurrency import run_in_threadpool
from langchain_cohere import CohereEmbeddings
from langchain_community.retrievers import BM25Retriever
from langchain_community.vectorstores import FAISS

from app.config import SEARCH_CACHE_IDLE_SECONDS, SEARCH_CACHE_SIZE
from app.database.storage import delete_file, file_exists, file_version, read_file, write_file
from app.vectorstore import pg_store
from app.utils.decrypt_content import decrypt_content
from app.utils.encrypt_content import encrypt_content

load_dotenv()

COHERE_API_KEY = os.getenv("COHERE_API_KEY")
EMBED_MODEL = "embed-english-v3.0"
EMBED_BATCH = 96  # Cohere's limit per request
BUCKET = "indexes"

# Initialize LangChain Cohere Embeddings
embeddings = CohereEmbeddings(
    model=EMBED_MODEL,
    cohere_api_key=COHERE_API_KEY,
)

# Confidential indexes are stored as JSON (never pickle, which can execute code when
# loaded), encrypted as a whole. Older versions also stored normal documents this way
# ("<id>.json"); those move to Postgres the first time they are needed.


def _name(doc_id: str, encrypted: bool) -> str:
    return f"{doc_id}.{'enc' if encrypted else 'json'}"


async def index_exists(doc_id: str, encrypted: bool) -> bool:
    if encrypted:
        return await file_exists(BUCKET, _name(doc_id, True))
    return await pg_store.has_chunks(doc_id) or await _move_legacy_index(doc_id)


async def delete_index(doc_id: str) -> None:
    forget_index(doc_id)
    await pg_store.delete_chunks(doc_id)
    for encrypted in (True, False):
        await delete_file(BUCKET, _name(doc_id, encrypted))


def _encode(chunks: List[str], vectors: np.ndarray) -> str:
    return json.dumps({
        "chunks": chunks,
        "shape": list(vectors.shape),
        "vectors": base64.b64encode(vectors.tobytes()).decode("ascii"),
    })


def _decode(content: str):
    data = json.loads(content)
    vectors = np.frombuffer(base64.b64decode(data["vectors"]), dtype=np.float32).reshape(data["shape"])
    return data["chunks"], vectors


async def _move_legacy_index(doc_id: str) -> bool:
    """Copies an old unencrypted GridFS index into Postgres, without calling Cohere again."""
    raw = await read_file(BUCKET, _name(doc_id, False))
    if raw is None:
        return False
    chunks, vectors = _decode(raw.decode())
    if chunks:
        await pg_store.replace_chunks(doc_id, chunks, vectors)
    await delete_file(BUCKET, _name(doc_id, False))
    return bool(chunks)


# 🔹 In-memory cache of built confidential indexes
# Downloading, decrypting and rebuilding FAISS + BM25 on every question is slow, so
# recently used confidential indexes stay in memory, per server process. An entry is
# reused only if the stored index file is unchanged (one tiny query checks this, so
# re-processing in another process is seen at once) and only with the same password
# that decrypted it. Decrypted data is never written to disk.

_PROCESS_SECRET = secrets.token_bytes(32)


@dataclass
class _Entry:
    version: Any         # id of the index file it was built from
    password_tag: bytes  # b"" for normal documents
    vectorstore: Any
    bm25: Any
    last_used: float


_cache: "OrderedDict[str, _Entry]" = OrderedDict()


def _password_tag(doc_id: str, password: Optional[str]) -> bytes:
    if not password:
        return b""
    # Keyed with a random per-process secret, so the tag reveals nothing outside this process
    return hmac.new(_PROCESS_SECRET, f"{doc_id}\0{password}".encode(), hashlib.sha256).digest()


def forget_index(doc_id: str) -> None:
    _cache.pop(doc_id, None)


def _drop_idle() -> None:
    now = time.monotonic()
    for key in [k for k, e in _cache.items() if now - e.last_used > SEARCH_CACHE_IDLE_SECONDS]:
        del _cache[key]


def _cached(doc_id: str, version: Any, tag: bytes) -> Optional[_Entry]:
    _drop_idle()  # on every search, so idle data never outlives its time by much
    entry = _cache.get(doc_id)
    if entry is None:
        return None
    if not hmac.compare_digest(entry.password_tag, tag):
        return None  # a different password never sees, or removes, the entry
    if entry.version != version:
        del _cache[doc_id]
        return None
    entry.last_used = time.monotonic()
    _cache.move_to_end(doc_id)
    return entry


def _remember(doc_id: str, entry: _Entry) -> None:
    if SEARCH_CACHE_SIZE <= 0:
        return
    _drop_idle()
    _cache[doc_id] = entry
    _cache.move_to_end(doc_id)
    while len(_cache) > SEARCH_CACHE_SIZE:
        _cache.popitem(last=False)


# 🔹 Embed the chunks and save them
async def add_document_embeddings(doc_id: str, chunks: List[str], password: Optional[str] = None):
    vectors = []
    for i in range(0, len(chunks), EMBED_BATCH):
        vectors += await run_in_threadpool(embeddings.embed_documents, chunks[i:i + EMBED_BATCH])
    array = np.asarray(vectors, dtype=np.float32).reshape(len(vectors), -1) if vectors else np.zeros((0, 0), np.float32)
    if password:
        content = await encrypt_content(_encode(chunks, array), password)
        await write_file(BUCKET, _name(doc_id, True), content.encode())
        forget_index(doc_id)
    else:
        await pg_store.replace_chunks(doc_id, chunks, array)
        await delete_file(BUCKET, _name(doc_id, False))  # an old-format copy, if any


# 🔹 Search by question using Hybrid Search (Manual RRF)
async def search_document(
    document_id: str, query: str, top_k: int = 5, password: Optional[str] = None
) -> List[dict]:
    if password:
        return await _search_confidential(document_id, query, top_k, password)
    query_vector = np.asarray(await run_in_threadpool(embeddings.embed_query, query), dtype=np.float32)
    by_vector, by_keyword = await pg_store.search_chunks(document_id, query_vector, query, top_k)
    return _fuse([by_vector, by_keyword], top_k)


def _fuse(rankings: List[List[str]], top_k: int) -> List[dict]:
    """Reciprocal Rank Fusion: chunks ranked high by either search come first."""
    scores = {}
    for ranking in rankings:
        for rank, text in enumerate(ranking):
            scores[text] = scores.get(text, 0.0) + 1.0 / (rank + 60)
    best = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    return [{"text": text, "distance": score} for text, score in best[:top_k]]


async def _search_confidential(document_id: str, query: str, top_k: int, password: str) -> List[dict]:
    name = _name(document_id, True)
    version = await file_version(BUCKET, name)
    if version is None:
        forget_index(document_id)
        return []

    tag = _password_tag(document_id, password)
    entry = _cached(document_id, version, tag)
    if entry is None:
        raw = await read_file(BUCKET, name)
        if raw is None:
            return []
        # Raises on a wrong password, so nothing is cached for it
        content = await decrypt_content(raw.decode(), password)
        vectorstore, bm25 = await run_in_threadpool(_build, content)
        entry = _Entry(version, tag, vectorstore, bm25, time.monotonic())
        _remember(document_id, entry)
    if entry.vectorstore is None:
        return []
    return await run_in_threadpool(_hybrid_search, entry.vectorstore, entry.bm25, query, top_k)


def _build(content: str):
    chunks, vectors = _decode(content)
    if not chunks:
        return None, None
    vectorstore = FAISS.from_embeddings(list(zip(chunks, vectors.tolist())), embeddings)
    bm25 = BM25Retriever.from_texts(chunks)
    return vectorstore, bm25


def _hybrid_search(vectorstore, bm25, query: str, top_k: int) -> List[dict]:
    faiss_results = vectorstore.similarity_search(query, k=top_k)
    # A copy, so concurrent searches never change the shared retriever
    bm25_results = bm25.model_copy(update={"k": top_k}).invoke(query)
    return _fuse([[d.page_content for d in faiss_results], [d.page_content for d in bm25_results]], top_k)
