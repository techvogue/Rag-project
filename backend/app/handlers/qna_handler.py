import logging
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId

from app.database.db import get_db
from app.models.document_model import DocumentModel
from app.models.qna_model import QAItem
from app.models.user_model import User
from app.services.document_pipeline_service import ensure_index
from app.services.llm_service import stream_answer
from app.services.qna_history_service import add_to_history, chat_key, load_history

logger = logging.getLogger(__name__)


async def process_qa_stream(
    document: DocumentModel, question: str, current_user: User, password: Optional[str] = None
):
    document_id = str(document.id)
    full_answer = ""

    try:
        # Derived once, used to read the history and to save the new answer
        key = await chat_key(document_id, password) if password else None
        # The last few messages are the chat memory
        items = await load_history(document_id, password, limit=3, key=key)
        await ensure_index(document, password)
        async for chunk in stream_answer(question, document_id, items, password):
            full_answer += chunk
            yield chunk
    except Exception:
        logger.exception("Answer generation failed")
        prefix = "\n\n" if full_answer else ""
        yield prefix + "Sorry, there was an issue generating the answer. Please try again later."
        # Don't save failed answers; they would pollute the chat memory
        return

    # Append the new QA pair to DB after streaming completes
    await add_to_history(document_id, QAItem(
        question=question,
        answer=full_answer,
        timestamp=datetime.now(timezone.utc),
        sources=None,
    ), key)

    # $inc, so concurrent requests don't overwrite the user record
    await (await get_db())["users"].update_one(
        {"_id": ObjectId(str(current_user.id))}, {"$inc": {"total_qna": 1}}
    )
