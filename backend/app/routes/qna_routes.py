from typing import List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import StreamingResponse

from app.config import ASK_PER_DAY, ASK_PER_MINUTE
from app.handlers.qna_handler import process_qa_stream
from app.models.user_model import User
from app.schemas.qna_schema import QAAskRequest, QAItemSchema
from app.services.qna_history_service import MAX_HISTORY, load_history
from app.utils.document_access import get_owned_document, require_ready, require_unlocked
from app.utils.get_current_user import get_current_user
from app.utils.rate_limit import DAY, MINUTE, enforce_rate_limit

router = APIRouter()


@router.post("/ask")
async def ask_question(
    body: QAAskRequest,
    current_user: User = Depends(get_current_user),
    x_unlock_token: Optional[str] = Header(None),
):
    document = await get_owned_document(body.document_id, current_user)
    require_ready(document)
    password = require_unlocked(document, current_user, x_unlock_token)
    await enforce_rate_limit("ask", current_user.id, ASK_PER_MINUTE, MINUTE)
    await enforce_rate_limit("ask", current_user.id, ASK_PER_DAY, DAY)

    # Return the generator as a plain text stream
    return StreamingResponse(
        process_qa_stream(document, body.question, current_user, password),
        media_type="text/plain",
    )


async def _history(document_id: str, current_user: User, token: Optional[str], limit: int):
    document = await get_owned_document(document_id, current_user)
    password = require_unlocked(document, current_user, token)
    try:
        items = await load_history(str(document.id), password, limit=limit)
    except ValueError:
        raise HTTPException(status_code=403, detail="Could not decrypt the chat history.")
    return items


@router.get("/qnaInitial", response_model=List[QAItemSchema])
async def get_recent_qnas(
    document_id: str,
    current_user: User = Depends(get_current_user),
    x_unlock_token: Optional[str] = Header(None),
):
    # Return the 3 most recent Q&As
    items = await _history(document_id, current_user, x_unlock_token, limit=3)
    return list(reversed(items))


@router.get("/qnaAll", response_model=List[QAItemSchema])
async def get_all_qnas(
    document_id: str,
    limit: int = Query(MAX_HISTORY, ge=1, le=MAX_HISTORY),
    current_user: User = Depends(get_current_user),
    x_unlock_token: Optional[str] = Header(None),
):
    # The most recent `limit` messages, oldest first
    return await _history(document_id, current_user, x_unlock_token, limit)
