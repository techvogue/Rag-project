import logging

from beanie import PydanticObjectId
from bson import ObjectId
from fastapi.concurrency import run_in_threadpool

from app.database.db import get_db
from app.models.document_model import DocumentModel
from app.models.qna_model import QADocument
from app.models.user_model import User
from app.services.document_pipeline_service import ensure_index, set_document_fields
from app.services.job_service import remove_job
from app.services.qna_history_service import load_history, save_encrypted_history
from app.utils.decrypt_content import decrypt_content
from app.utils.encrypt_content import encrypt_content, is_current_format
from app.utils.verify_password import verify_password
from app.vectorstore.faiss_index import delete_index

logger = logging.getLogger(__name__)


async def get_documents_by_user(user_id: PydanticObjectId, skip: int, limit: int):
    return await DocumentModel.find({"user_id": user_id}).sort("-created_at").skip(skip).limit(limit).to_list()


async def delete_document_data(document: DocumentModel, user: User) -> None:
    document_id = str(document.id)
    # The document goes first so a running job can't save results to it
    await document.delete()
    await remove_job(document_id)
    await QADocument.find({"document_id": document_id}).delete()
    await delete_index(document_id)
    await (await get_db())["users"].update_one(
        {"_id": ObjectId(str(user.id))}, {"$pull": {"documents": ObjectId(document_id)}}
    )


async def unlock_confidential_document(document: DocumentModel, password: str) -> dict:
    if document.is_confidential != "yes":
        return {"summary": document.summary or "", "transcription": document.transcription or ""}

    if not document.hashed_password:
        raise ValueError("Password is not set for this confidential document.")
    if not await run_in_threadpool(verify_password, password, document.hashed_password):
        raise ValueError("Incorrect password.")

    result = {"summary": "", "transcription": ""}
    if document.transcription:
        result["transcription"] = await decrypt_content(document.transcription, password)
    if document.summary:
        try:
            result["summary"] = await decrypt_content(document.summary, password)
        except ValueError:
            # Older documents have an unencrypted, unusable summary; don't block the unlock
            logger.warning("Could not decrypt summary for document %s", document.id)
    return result


async def upgrade_legacy_data(document: DocumentModel, content: dict, password: str) -> None:
    """Moves older confidential documents to the current encryption."""
    fields = {}
    for name in ("transcription", "summary"):
        stored = getattr(document, name)
        if stored and content[name] and not is_current_format(stored):
            fields[name] = await encrypt_content(content[name], password)
    if fields:
        await set_document_fields(str(document.id), fields)

    record, items = await load_history(str(document.id), password)
    if record.qas or (record.encrypted_qas and not is_current_format(record.encrypted_qas)):
        await save_encrypted_history(record, items, password)
    await ensure_index(document, password)
