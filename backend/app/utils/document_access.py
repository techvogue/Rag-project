from typing import Optional

from beanie import PydanticObjectId
from fastapi import HTTPException

from app.models.document_model import DocumentModel
from app.models.user_model import User
from app.utils.unlock_token import password_from_unlock_token


async def get_owned_document(document_id, current_user: User) -> DocumentModel:
    """Same 404 for missing and foreign documents, so IDs can't be probed."""
    try:
        object_id = PydanticObjectId(document_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid document ID format")

    document = await DocumentModel.get(object_id)
    if not document or document.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found.")
    return document


def require_ready(document: DocumentModel) -> None:
    if document.status != "ready":
        raise HTTPException(status_code=409, detail="Document is not ready yet.")


def require_unlocked(document: DocumentModel, current_user: User, token: Optional[str]) -> Optional[str]:
    """Returns the document password for confidential documents, None for others."""
    if document.is_confidential != "yes":
        return None
    return password_from_unlock_token(token, current_user.id, document.id)
