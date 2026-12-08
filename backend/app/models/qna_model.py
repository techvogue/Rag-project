from beanie import Document
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime, timezone


class QAItem(BaseModel):
    question: str
    answer: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))  
    used_fallback: bool = False
    sources: Optional[List[str]] = None


class QADocument(Document):
    """Old format: a whole chat in one record. Kept only to move old chats into
    the chat_messages collection (see qna_history_service)."""
    document_id: str
    total_qas: int = 0
    qas: List[QAItem] = []
    encrypted_qas: Optional[str] = None  # Used instead of qas for confidential documents

    class Settings:
        name = "qa_pairs"
