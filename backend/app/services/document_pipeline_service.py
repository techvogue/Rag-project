from typing import Optional

from bson import ObjectId

from app.database.db import get_db
from app.models.document_model import DocumentModel
from app.services.summary_service import summarize_text
from app.utils.chunk_utils import split_text_into_chunks
from app.utils.decrypt_content import decrypt_content
from app.utils.encrypt_content import encrypt_content
from app.utils.errors import ProcessingError
from app.vectorstore.search_index import add_document_embeddings, delete_index, index_exists


async def set_document_fields(document_id: str, fields: dict) -> bool:
    """Updates without upserting, so a document deleted meanwhile is not recreated."""
    documents = (await get_db())["documents"]
    result = await documents.update_one({"_id": ObjectId(document_id)}, {"$set": fields})
    return result.matched_count > 0


async def process_text(document_id: str, text: str, password: Optional[str] = None) -> None:
    """Indexes, summarizes and stores the text. A password makes everything encrypted."""
    text = (text or "").strip()
    if not text:
        raise ProcessingError("No readable text or speech was found.")

    chunks = await split_text_into_chunks(text)
    await add_document_embeddings(document_id, chunks, password)
    summary = await summarize_text(text)

    if password:
        text = await encrypt_content(text, password)
        summary = await encrypt_content(summary, password)

    stored = await set_document_fields(document_id, {
        "transcription": text,
        "summary": summary,
        "status": "ready",
        "error": None,
    })
    if not stored:
        await delete_index(document_id)


async def ensure_index(document: DocumentModel, password: Optional[str] = None) -> None:
    """Rebuilds a missing index, for documents that used the old on-disk format."""
    document_id = str(document.id)
    if not document.transcription or await index_exists(document_id, bool(password)):
        return

    text = document.transcription
    if password:
        text = await decrypt_content(text, password)
    chunks = await split_text_into_chunks(text)
    if chunks:
        await add_document_embeddings(document_id, chunks, password)
