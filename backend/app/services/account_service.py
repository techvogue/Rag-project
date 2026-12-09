from bson import ObjectId

from app.database.db import get_db
from app.models.document_model import DocumentModel
from app.models.user_model import User
from app.services.account_token_service import delete_tokens
from app.services.document_service import delete_document_data


async def delete_account(user: User) -> None:
    """The user goes last, so a failure part-way can be retried."""
    async for document in DocumentModel.find({"user_id": user.id}):
        await delete_document_data(document, user)
    await delete_tokens(user.id)
    await (await get_db())["users"].delete_one({"_id": ObjectId(str(user.id))})
