import logging

from fastapi import HTTPException
from beanie import PydanticObjectId
from app.services.document_service import get_documents_by_user, delete_document_data
from app.schemas.document_schema import DocumentResponse, UnlockDocumentRequest, UnlockDocumentResponse, to_document_response
from app.models.user_model import User
from app.services.document_service import unlock_confidential_document, upgrade_legacy_data
from app.config import UNLOCK_PER_DOCUMENT_15MIN
from app.utils.document_access import get_owned_document, require_ready
from app.utils.rate_limit import MINUTE, enforce_rate_limit
from app.utils.unlock_token import create_unlock_token

logger = logging.getLogger(__name__)

async def fetch_user_documents(current_user: User, skip:int, limit:int):
    documents = await get_documents_by_user(current_user.id,skip, limit)

    return [to_document_response(doc) for doc in documents]


async def fetch_document_by_id(doc_id: PydanticObjectId, current_user: User) -> DocumentResponse:
    return to_document_response(await get_owned_document(doc_id, current_user))


async def delete_document_handler(doc_id: PydanticObjectId, current_user: User):
    document = await get_owned_document(doc_id, current_user)
    await delete_document_data(document, current_user)
    return {"message": "Document deleted successfully."}


async def unlock_document_handler(doc_id: PydanticObjectId, request: UnlockDocumentRequest, current_user: User):
    document = await get_owned_document(doc_id, current_user)
    require_ready(document)
    await enforce_rate_limit("unlock", document.id, UNLOCK_PER_DOCUMENT_15MIN, 15 * MINUTE)

    try:
        # Decrypt both summary and transcription
        result = await unlock_confidential_document(document, request.password)
    except ValueError as e:
        raise HTTPException(status_code=403, detail=str(e))

    token = None
    if document.is_confidential == "yes":
        try:
            await upgrade_legacy_data(document, result, request.password)
        except Exception:
            logger.exception("Could not upgrade older data for document %s", document.id)
        token = create_unlock_token(current_user.id, document.id, request.password)

    return UnlockDocumentResponse(
        summary=result['summary'], transcription=result['transcription'], unlock_token=token
    )
