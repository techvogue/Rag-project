from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class DocumentResponse(BaseModel):
    id: Optional[str] = None
    alias: str
    summary: Optional[str]
    transcription: Optional[str] 
    filelink: Optional[str]
    filetype: str
    is_confidential: str
    created_at: datetime
    total_qas:Optional[int]=0
    status: str = "ready"
    error: Optional[str] = None


class UnlockDocumentRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=128)

class UnlockDocumentResponse(BaseModel):
    summary : str
    transcription : str
    unlock_token: Optional[str] = None

def to_document_response(doc) -> DocumentResponse:
    return DocumentResponse(
        id=str(doc.id),
        alias=doc.alias,
        summary=None if doc.is_confidential == "yes" else doc.summary,
        transcription=None if doc.is_confidential == "yes" else doc.transcription,
        filelink=doc.filelink,
        filetype=doc.filetype,
        is_confidential=doc.is_confidential,
        created_at=doc.created_at,
        status=doc.status,
        error=doc.error,
    )
