"""Chat history: one MongoDB record per question and answer.

One record per message means a chat can grow without hitting MongoDB's 16 MB
record limit, and two answers saved at the same time can't overwrite each other.
For confidential documents each message is encrypted with AES-256-GCM, using a
key derived from the document password once per request.
"""
import hashlib
import json
import logging
import os
from base64 import urlsafe_b64decode, urlsafe_b64encode
from typing import List, Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi.concurrency import run_in_threadpool
from pymongo.errors import BulkWriteError

from app.database.db import get_db
from app.models.qna_model import QADocument, QAItem
from app.utils.decrypt_content import decrypt_content
from app.utils.derive_key import ITERATIONS, derive_key

logger = logging.getLogger(__name__)

COLLECTION = "chat_messages"
MESSAGE_VERSION = "c1:"
MAX_HISTORY = 500


async def _messages():
    return (await get_db())[COLLECTION]


async def chat_key(document_id: str, password: str) -> bytes:
    # The salt only has to be unique per key, and document ids are unique
    salt = hashlib.sha256(f"insightflow-chat:{document_id}".encode()).digest()[:16]
    return await run_in_threadpool(derive_key, password, salt, ITERATIONS)


def _aad(document_id: str) -> bytes:
    # Ties each message to its document, so it can't be moved to another chat
    return f"{MESSAGE_VERSION}{document_id}".encode()


def _seal(key: bytes, document_id: str, item: QAItem) -> str:
    nonce = os.urandom(12)
    plaintext = json.dumps(item.model_dump(mode="json")).encode()
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, _aad(document_id))
    return MESSAGE_VERSION + urlsafe_b64encode(nonce + ciphertext).decode()


def _open(key: bytes, document_id: str, sealed: str) -> QAItem:
    data = urlsafe_b64decode(sealed[len(MESSAGE_VERSION):])
    plaintext = AESGCM(key).decrypt(data[:12], data[12:], _aad(document_id))
    return QAItem(**json.loads(plaintext))


def _to_record(document_id: str, item: QAItem, key: Optional[bytes]) -> dict:
    record = {"document_id": document_id, "created_at": item.timestamp}
    if key:
        record["data"] = _seal(key, document_id, item)
    else:
        record.update(item.model_dump())
    return record


async def add_to_history(document_id: str, item: QAItem, key: Optional[bytes]) -> None:
    """A plain insert, so concurrent answers never overwrite each other."""
    await (await _messages()).insert_one(_to_record(document_id, item, key))


async def load_history(
    document_id: str, password: Optional[str], limit: int = MAX_HISTORY, key: Optional[bytes] = None
) -> List[QAItem]:
    """The most recent `limit` messages, oldest first. Raises ValueError if they can't be decrypted."""
    if password and key is None:
        key = await chat_key(document_id, password)
    await migrate_legacy_history(document_id, password, key)

    cursor = (await _messages()).find({"document_id": document_id}).sort(
        [("created_at", -1), ("_id", -1)]
    ).limit(limit)
    records = list(reversed(await cursor.to_list(length=limit)))

    items = []
    for record in records:
        if "data" in record:
            if not key:
                continue  # Encrypted, and no password given
            try:
                items.append(await run_in_threadpool(_open, key, document_id, record["data"]))
            except Exception:
                raise ValueError("Could not decrypt the chat history.") from None
        else:
            items.append(QAItem(**{k: v for k, v in record.items() if k in QAItem.model_fields}))
    return items


async def migrate_legacy_history(document_id: str, password: Optional[str], key: Optional[bytes]) -> None:
    """Moves a chat from the old single-record format into one record per message.

    Safe to run twice at once: each old message gets a fixed legacy_key, which is
    unique, so a second copy is rejected.
    """
    legacy = await QADocument.find_one({"document_id": document_id})
    if not legacy:
        return
    if legacy.encrypted_qas and not password:
        return  # Needs the password; it moves on the next unlocked visit

    items: List[QAItem] = []
    if legacy.encrypted_qas:
        decrypted = json.loads(await decrypt_content(legacy.encrypted_qas, password))
        items = [QAItem(**item) for item in decrypted]
    items += list(legacy.qas)
    if items and password and key is None:
        key = await chat_key(document_id, password)

    records = []
    for index, item in enumerate(items):
        record = _to_record(document_id, item, key if password else None)
        record["legacy_key"] = f"{document_id}:{index}"
        records.append(record)
    if records:
        try:
            await (await _messages()).insert_many(records, ordered=False)
        except BulkWriteError as error:
            # 11000 = already moved by a concurrent request
            if any(e.get("code") != 11000 for e in error.details.get("writeErrors", [])):
                raise
    await legacy.delete()
    logger.info("Moved %d chat messages of document %s to the new format", len(records), document_id)


async def delete_history(document_id: str) -> None:
    await (await _messages()).delete_many({"document_id": document_id})
    await QADocument.find({"document_id": document_id}).delete()
