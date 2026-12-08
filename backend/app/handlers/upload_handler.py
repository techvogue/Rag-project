import os
from typing import Optional

from bson import ObjectId
from fastapi import HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.database.db import get_db
from app.models.document_model import DocumentModel
from app.models.user_model import User
from app.schemas.document_schema import DocumentResponse, to_document_response
from app.schemas.upload_schema import DocumentLinkUploadRequest, DocumentUploadRequest
from app.services.file_service import SUPPORTED_DOCUMENTS
from app.services.job_service import enqueue, remove_job
from app.utils.file_utils import get_file_size, get_file_type
from app.utils.hash_password import hash_password
from app.utils.url_guard import validate_public_url

MAX_SIZE_MB = {"video": 50, "audio": 50, "document": 30}


async def _create(
    current_user: User,
    upload_data: DocumentUploadRequest,
    file_type: str,
    filelink: Optional[str] = None,
    **job,
) -> DocumentResponse:
    is_confidential = upload_data.is_confidential.lower() == "yes"
    password = upload_data.password if is_confidential else None

    # The user's own summary is not stored; processing generates one
    document = DocumentModel(
        user_id=current_user.id,
        alias=upload_data.alias,
        filelink=filelink,
        hashed_password=await run_in_threadpool(hash_password, password) if password else None,
        filetype=file_type,
        is_confidential="yes" if is_confidential else "no",
        status="queued",
    )
    await document.insert()
    document_id = str(document.id)
    try:
        await enqueue(document_id, file_type=file_type, password=password, **job)
        await (await get_db())["users"].update_one(
            {"_id": ObjectId(str(current_user.id))}, {"$push": {"documents": ObjectId(document_id)}}
        )
    except BaseException:
        await remove_job(document_id)
        await document.delete()
        raise
    return to_document_response(document)


async def handle_file_upload(
    file: UploadFile, upload_data: DocumentUploadRequest, current_user: User
) -> DocumentResponse:
    try:
        file_type = get_file_type(file.filename)
    except ValueError:
        raise HTTPException(status_code=400, detail="Unsupported file type.")

    extension = os.path.splitext(file.filename)[1].lower()
    if file_type == "document" and extension not in SUPPORTED_DOCUMENTS:
        raise HTTPException(status_code=400, detail="Only PDF, DOCX and TXT documents are supported.")

    limit = MAX_SIZE_MB[file_type]
    if await get_file_size(file) > limit:
        raise HTTPException(status_code=400, detail=f"File exceeds the {limit}MB limit.")

    data = await file.read()
    return await _create(current_user, upload_data, file_type, data=data, extension=extension)


async def handle_link_upload(upload_data: DocumentLinkUploadRequest, current_user: User) -> DocumentResponse:
    link = str(upload_data.filelink)
    try:
        validate_public_url(link)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    # The worker corrects the type once the file is downloaded
    return await _create(current_user, upload_data, "video", filelink=link, link=link)
