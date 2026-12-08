import base64
import json
import os
from typing import List, Optional

import numpy as np
from dotenv import load_dotenv
from fastapi.concurrency import run_in_threadpool
from langchain_cohere import CohereEmbeddings
from langchain_community.retrievers import BM25Retriever
from langchain_community.vectorstores import FAISS

from app.database.storage import delete_file, file_exists, read_file, write_file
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
    for encrypted in (True, False):
        await delete_file(BUCKET, _name(doc_id, encrypted))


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


# 🔹 Search by question using Hybrid Search (Manual RRF)
async def search_faiss_by_document(
    document_id: str, query: str, top_k: int = 5, password: Optional[str] = None
) -> List[dict]:
    raw = await read_file(BUCKET, _name(document_id, bool(password)))
    if raw is None:
        return []

    content = raw.decode()
    if password:
        content = await decrypt_content(content, password)
    return await run_in_threadpool(_hybrid_search, content, query, top_k)


def _hybrid_search(content: str, query: str, top_k: int) -> List[dict]:
    data = json.loads(content)
    chunks = data["chunks"]
    if not chunks:
        return []
    vectors = np.frombuffer(base64.b64decode(data["vectors"]), dtype=np.float32).reshape(data["shape"])

    vectorstore = FAISS.from_embeddings(list(zip(chunks, vectors.tolist())), embeddings)
    faiss_results = vectorstore.similarity_search(query, k=top_k)

    bm25_retriever = BM25Retriever.from_texts(chunks)
    bm25_retriever.k = top_k
    bm25_results = bm25_retriever.invoke(query)

    # Reciprocal Rank Fusion (RRF)
    doc_scores = {}
    for results in (faiss_results, bm25_results):
        for rank, doc in enumerate(results):
            doc_scores[doc.page_content] = doc_scores.get(doc.page_content, 0.0) + (1.0 / (rank + 60))

    # Sort by RRF score descending
    sorted_docs = sorted(doc_scores.items(), key=lambda x: x[1], reverse=True)
    return [{"text": text, "distance": score} for text, score in sorted_docs[:top_k]]
