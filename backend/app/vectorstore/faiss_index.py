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

# Indexes are stored in MongoDB as JSON (never pickle, which can execute code when
# loaded). With a password, the whole index is encrypted.


def _name(doc_id: str, encrypted: bool) -> str:
    return f"{doc_id}.{'enc' if encrypted else 'json'}"


async def index_exists(doc_id: str, encrypted: bool) -> bool:
    return await file_exists(BUCKET, _name(doc_id, encrypted))


async def delete_index(doc_id: str) -> None:
    forget_index(doc_id)
    for encrypted in (True, False):
        await delete_file(BUCKET, _name(doc_id, encrypted))


# 🔹 In-memory cache of built search indexes
# Building FAISS + BM25 (and decrypting a confidential index) on every question is
# slow, so recently used indexes stay in memory, per server process. An entry is
# reused only if the stored index file is unchanged (one tiny query checks this, so
# re-processing in another process is seen at once) and, for confidential documents,
# only with the same password that decrypted it. Decrypted data is never written to disk.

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
    array = np.asarray(vectors, dtype=np.float32)
    content = json.dumps({
        "chunks": chunks,
        "shape": list(array.shape),
        "vectors": base64.b64encode(array.tobytes()).decode("ascii"),
    })
    if password:
        content = await encrypt_content(content, password)
    await write_file(BUCKET, _name(doc_id, bool(password)), content.encode())
    forget_index(doc_id)


# 🔹 Search by question using Hybrid Search (Manual RRF)
async def search_faiss_by_document(
    document_id: str, query: str, top_k: int = 5, password: Optional[str] = None
) -> List[dict]:
    name = _name(document_id, bool(password))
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
        content = raw.decode()
        if password:
            # Raises on a wrong password, so nothing is cached for it
            content = await decrypt_content(content, password)
        vectorstore, bm25 = await run_in_threadpool(_build, content)
        entry = _Entry(version, tag, vectorstore, bm25, time.monotonic())
        _remember(document_id, entry)
    if entry.vectorstore is None:
        return []
    return await run_in_threadpool(_hybrid_search, entry.vectorstore, entry.bm25, query, top_k)


def _build(content: str):
    data = json.loads(content)
    chunks = data["chunks"]
    if not chunks:
        return None, None
    vectors = np.frombuffer(base64.b64decode(data["vectors"]), dtype=np.float32).reshape(data["shape"])
    vectorstore = FAISS.from_embeddings(list(zip(chunks, vectors.tolist())), embeddings)
    bm25 = BM25Retriever.from_texts(chunks)
    return vectorstore, bm25


def _hybrid_search(vectorstore, bm25, query: str, top_k: int) -> List[dict]:
    faiss_results = vectorstore.similarity_search(query, k=top_k)
    # A copy, so concurrent searches never change the shared retriever
    bm25_results = bm25.model_copy(update={"k": top_k}).invoke(query)

    # Reciprocal Rank Fusion (RRF)
    doc_scores = {}
    for results in (faiss_results, bm25_results):
        for rank, doc in enumerate(results):
            doc_scores[doc.page_content] = doc_scores.get(doc.page_content, 0.0) + (1.0 / (rank + 60))

    # Sort by RRF score descending
    sorted_docs = sorted(doc_scores.items(), key=lambda x: x[1], reverse=True)
    return [{"text": text, "distance": score} for text, score in sorted_docs[:top_k]]
