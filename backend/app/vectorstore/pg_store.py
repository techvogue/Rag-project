"""Search store for normal documents: chunks and their vectors in Postgres with pgvector.

Vector search uses pgvector's cosine distance. Keyword search uses Postgres full-text
search. Each search runs within one document, so it is an exact scan of that
document's chunks through the primary key; no approximate (HNSW) index is needed.
Confidential documents never come here; their index stays encrypted in MongoDB.
"""
import logging
import os
from typing import List, Optional

import asyncpg
import numpy as np
from pgvector.asyncpg import register_vector

from app.config import POSTGRES_POOL_SIZE

logger = logging.getLogger(__name__)

# Any number; serializes schema setup when several processes start at once
_SCHEMA_LOCK = 7_204_118_351

SCHEMA = """
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS document_chunks (
    document_id text NOT NULL,
    position integer NOT NULL,
    content text NOT NULL,
    embedding vector NOT NULL,
    content_tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
    PRIMARY KEY (document_id, position)
);
CREATE INDEX IF NOT EXISTS document_chunks_tsv ON document_chunks USING gin (content_tsv);
"""

_pool: Optional[asyncpg.Pool] = None


async def connect_to_postgres(uri: Optional[str] = None) -> None:
    global _pool
    uri = uri or os.getenv("POSTGRES_URI")
    if not uri:
        raise ValueError("POSTGRES_URI is missing in environment variables.")
    await disconnect_from_postgres()  # never leak an earlier pool
    conn = await asyncpg.connect(uri, timeout=10)
    try:
        async with conn.transaction():
            await conn.execute("SELECT pg_advisory_xact_lock($1)", _SCHEMA_LOCK)
            await conn.execute(SCHEMA)
    finally:
        await conn.close()
    _pool = await asyncpg.create_pool(
        uri, min_size=1, max_size=POSTGRES_POOL_SIZE, init=register_vector, timeout=10
    )
    logger.info("Connected to Postgres")


async def disconnect_from_postgres() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


def get_pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("Postgres pool is not initialized.")
    return _pool


async def ping() -> None:
    await get_pool().fetchval("SELECT 1")


async def replace_chunks(document_id: str, chunks: List[str], vectors: np.ndarray) -> None:
    """Swaps the document's chunks in one transaction, so searches never see a half-written index."""
    rows = [(document_id, i, text, vector) for i, (text, vector) in enumerate(zip(chunks, vectors))]
    async with get_pool().acquire() as conn, conn.transaction():
        await conn.execute("DELETE FROM document_chunks WHERE document_id = $1", document_id)
        if rows:
            await conn.executemany(
                "INSERT INTO document_chunks (document_id, position, content, embedding) VALUES ($1, $2, $3, $4)",
                rows,
            )


async def delete_chunks(document_id: str) -> None:
    await get_pool().execute("DELETE FROM document_chunks WHERE document_id = $1", document_id)


async def has_chunks(document_id: str) -> bool:
    return await get_pool().fetchval(
        "SELECT EXISTS (SELECT 1 FROM document_chunks WHERE document_id = $1)", document_id
    )


async def search_chunks(document_id: str, query_vector: np.ndarray, query: str, top_k: int):
    """Returns (by meaning, by keywords): two ranked lists of chunk texts."""
    pool = get_pool()
    by_vector = await pool.fetch(
        "SELECT content FROM document_chunks WHERE document_id = $1 ORDER BY embedding <=> $2 LIMIT $3",
        document_id, query_vector, top_k,
    )
    by_keyword = await pool.fetch(
        """
        SELECT content FROM document_chunks, websearch_to_tsquery('english', $2) AS q
        WHERE document_id = $1 AND content_tsv @@ q
        ORDER BY ts_rank_cd(content_tsv, q) DESC, position
        LIMIT $3
        """,
        document_id, query, top_k,
    )
    return [r["content"] for r in by_vector], [r["content"] for r in by_keyword]
