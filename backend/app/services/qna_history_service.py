import json
from typing import List, Optional

from app.database.db import get_db
from app.models.qna_model import QADocument, QAItem
from app.utils.decrypt_content import decrypt_content
from app.utils.encrypt_content import encrypt_content


async def load_history(document_id: str, password: Optional[str]):
    """Returns the chat record (new if missing) and its Q&A items, decrypted if needed."""
    record = await QADocument.find_one({"document_id": document_id})
    if not record:
        record = QADocument(document_id=document_id, qas=[], total_qas=0)

    items: List[QAItem] = list(record.qas)
    if password and record.encrypted_qas:
        decrypted = json.loads(await decrypt_content(record.encrypted_qas, password))
        items = [QAItem(**item) for item in decrypted] + items
    return record, items


async def save_encrypted_history(record: QADocument, items: List[QAItem], password: str) -> None:
    record.encrypted_qas = await encrypt_content(
        json.dumps([item.model_dump(mode="json") for item in items]), password
    )
    record.qas = []
    record.total_qas = len(items)
    await record.save()


async def add_to_history(document_id: str, item: QAItem, password: Optional[str]) -> None:
    if password:
        # Reload, because the history may have changed while the answer streamed
        record, items = await load_history(document_id, password)
        await save_encrypted_history(record, items + [item], password)
    else:
        await (await get_db())["qa_pairs"].update_one(
            {"document_id": document_id},
            {"$push": {"qas": item.model_dump()}, "$inc": {"total_qas": 1}},
            upsert=True,
        )
