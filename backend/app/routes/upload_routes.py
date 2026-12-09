from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, status, Request
from typing import Optional
from pydantic import ValidationError
from app.schemas.upload_schema import DocumentUploadRequest, DocumentLinkUploadRequest
from app.schemas.document_schema import DocumentResponse
from app.handlers.upload_handler import handle_file_upload, handle_link_upload
from app.utils.get_current_user import get_verified_user
from app.models.user_model import User
from app.config import UPLOAD_PER_DAY, UPLOAD_PER_HOUR
from app.utils.rate_limit import DAY, HOUR, enforce_rate_limit

router = APIRouter()


async def limit_uploads(current_user: User):
    await enforce_rate_limit("upload", current_user.id, UPLOAD_PER_HOUR, HOUR)
    await enforce_rate_limit("upload", current_user.id, UPLOAD_PER_DAY, DAY)


@router.post("/file", response_model=DocumentResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_file(
    request: Request,
    file: UploadFile = File(...),
    alias: str = Form(...),
    summary: Optional[str] = Form(None),
    is_confidential: str = Form(...),
    password: Optional[str] = Form(None),
    current_user: User = Depends(get_verified_user)
):
    """
    Upload a file (audio, video, or document).
    """
    try:
        upload_data = DocumentUploadRequest(
            alias=alias,
            summary=summary,
            is_confidential=is_confidential,
            password=password
        )
    except ValidationError as e:
        # Only the messages; the full error would echo the password
        raise HTTPException(status_code=422, detail="; ".join(err["msg"] for err in e.errors()))
    await limit_uploads(current_user)

    return await handle_file_upload(file, upload_data, current_user)


@router.post("/link", response_model=DocumentResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_file_via_link(
    request: Request,
    upload_data: DocumentLinkUploadRequest,
    current_user: User = Depends(get_verified_user)
):
    """
    Upload a file via link (audio, video, or document).
    """
    await limit_uploads(current_user)
    return await handle_link_upload(upload_data, current_user)
