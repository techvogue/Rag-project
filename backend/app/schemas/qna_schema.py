from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class QAItemSchema(BaseModel):
    question: str
    answer: Optional[str] = None
    timestamp: datetime
    used_fallback: bool
    sources: Optional[List[str]] = None

    class Config:
        from_attributes = True

class QADocumentSchema(BaseModel):
    document_id: str
    total_qas: int
    qas: List[QAItemSchema]

    class Config:
        from_attributes = True

class QAAskRequest(BaseModel):
    document_id: str
    question: str = Field(..., min_length=1, max_length=4000)
