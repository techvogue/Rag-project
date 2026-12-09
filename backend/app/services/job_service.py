import asyncio
import logging
import os
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from bson import ObjectId
from cryptography.fernet import InvalidToken
from fastapi.concurrency import run_in_threadpool
from pymongo import ReturnDocument

from app.database.db import get_db
from app.database.storage import delete_file, read_file, write_file
from app.services.document_pipeline_service import process_text, set_document_fields
from app.services.download_service import download_public_file
from app.services.file_service import extract_audio_from_video, extract_text_from_document
from app.services.transcription_service import transcribe_with_assemblyai
from app.services.youtube_service import download_youtube_audio
from app.utils.errors import ProcessingError
from app.utils.file_utils import detect_media_type
from app.utils.server_crypto import server_fernet
from app.utils.url_guard import youtube_url
from app.vectorstore.search_index import delete_index

logger = logging.getLogger(__name__)

UPLOADS = "uploads"
MAX_ATTEMPTS = 3
LEASE_SECONDS = 120
HEARTBEAT_SECONDS = 30
IDLE_SECONDS = 2
MAX_LINK_FILE_SIZE_MB = 100

# A job is one record in MongoDB. A worker holds it through a lease that it keeps
# renewing; if the worker dies, the lease runs out and another worker takes over.


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _jobs():
    return (await get_db())["jobs"]


async def enqueue(
    document_id: str,
    file_type: Optional[str] = None,
    extension: str = "",
    data: Optional[bytes] = None,
    link: Optional[str] = None,
    password: Optional[str] = None,
) -> None:
    """The waiting file and password are encrypted, and deleted when the job ends."""
    fernet = server_fernet("job")
    if data is not None:
        await write_file(UPLOADS, document_id, await run_in_threadpool(fernet.encrypt, data))
    await (await _jobs()).insert_one({
        "_id": ObjectId(document_id),
        "file_type": file_type,
        "extension": extension,
        "link": link,
        "secret": fernet.encrypt(password.encode()).decode() if password else None,
        "state": "queued",
        "attempts": 0,
        "run_after": _now(),
        "created_at": _now(),
    })


async def remove_job(document_id: str) -> None:
    await (await _jobs()).delete_one({"_id": ObjectId(document_id)})
    await delete_file(UPLOADS, document_id)


async def _claim(owner: str):
    now = _now()
    return await (await _jobs()).find_one_and_update(
        {"$or": [
            {"state": "queued", "run_after": {"$lte": now}},
            {"state": "processing", "lease_until": {"$lt": now}},
        ]},
        {
            "$set": {"state": "processing", "owner": owner, "lease_until": now + timedelta(seconds=LEASE_SECONDS)},
            "$inc": {"attempts": 1},
        },
        sort=[("created_at", 1)],
        return_document=ReturnDocument.AFTER,
    )


async def _keep_lease(job, owner: str, work: asyncio.Task) -> None:
    while True:
        await asyncio.sleep(HEARTBEAT_SECONDS)
        try:
            result = await (await _jobs()).update_one(
                {"_id": job["_id"], "owner": owner},
                {"$set": {"lease_until": _now() + timedelta(seconds=LEASE_SECONDS)}},
            )
        except Exception:
            logger.warning("Could not renew the lease of job %s", job["_id"])
            continue
        if result.matched_count == 0:  # deleted, or taken over by another worker
            work.cancel()
            return


async def _extract_text(job, directory: str) -> str:
    document_id = str(job["_id"])
    file_type = job["file_type"]

    if job["link"]:
        youtube_link = youtube_url(job["link"])
        if youtube_link:
            path = await run_in_threadpool(download_youtube_audio, youtube_link, directory)
            return await transcribe_with_assemblyai(path)
        path = os.path.join(directory, "download")
        await download_public_file(job["link"], path, MAX_LINK_FILE_SIZE_MB)
        file_type = await run_in_threadpool(detect_media_type, path)
        if file_type not in ("audio", "video"):
            raise ProcessingError("Only audio and video links are allowed.")
        await set_document_fields(document_id, {"filetype": file_type})
    else:
        encrypted = await read_file(UPLOADS, document_id)
        if encrypted is None:
            raise ProcessingError("The uploaded file is missing. Please upload it again.")
        data = await run_in_threadpool(server_fernet("job").decrypt, encrypted)
        path = os.path.join(directory, "upload" + job["extension"])
        await run_in_threadpool(_write, path, data)

    if file_type == "document":
        return await run_in_threadpool(extract_text_from_document, path)
    if file_type == "video":
        path = await run_in_threadpool(extract_audio_from_video, path, os.path.join(directory, "audio.mp3"))
    return await transcribe_with_assemblyai(path)


def _write(path: str, data: bytes) -> None:
    with open(path, "wb") as f:
        f.write(data)


async def _process(job) -> None:
    document_id = str(job["_id"])
    try:
        await set_document_fields(document_id, {"status": "processing"})
        password = None
        if job["secret"]:
            password = server_fernet("job").decrypt(job["secret"].encode()).decode()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
            text = await _extract_text(job, directory)
        await process_text(document_id, text, password)
    except InvalidToken as e:
        raise ProcessingError("The upload could not be read. Please upload it again.") from e


async def _fail(job, message: str) -> None:
    document_id = str(job["_id"])
    if not await set_document_fields(document_id, {"status": "failed", "error": message}):
        await delete_index(document_id)
    await remove_job(document_id)


async def run_job(job, owner: str) -> None:
    if job["attempts"] > MAX_ATTEMPTS:
        await _fail(job, "Processing failed. Please try again later.")
        return

    work = asyncio.create_task(_process(job))
    heartbeat = asyncio.create_task(_keep_lease(job, owner, work))
    try:
        await work
    except asyncio.CancelledError:
        if not work.done():
            work.cancel()
        if asyncio.current_task().cancelling():
            raise  # shutting down; the lease runs out and the job is retried
        logger.info("Job %s was deleted or taken over", job["_id"])
        if not await (await get_db())["documents"].find_one({"_id": job["_id"]}, {"_id": 1}):
            await delete_index(str(job["_id"]))
    except ProcessingError as e:
        logger.info("Job %s failed: %s", job["_id"], e)
        await _fail(job, str(e))
    except Exception:
        logger.exception("Job %s failed on attempt %s", job["_id"], job["attempts"])
        if job["attempts"] >= MAX_ATTEMPTS:
            await _fail(job, "Processing failed. Please try again later.")
        else:
            await (await _jobs()).update_one(
                {"_id": job["_id"], "owner": owner},
                {"$set": {"state": "queued", "run_after": _now() + timedelta(seconds=30 * 2 ** job["attempts"])}},
            )
            await set_document_fields(str(job["_id"]), {"status": "queued"})
    else:
        await remove_job(str(job["_id"]))
    finally:
        heartbeat.cancel()


async def run_worker() -> None:
    owner = uuid.uuid4().hex
    logger.info("Worker started")
    while True:
        try:
            job = await _claim(owner)
            if job:
                await run_job(job, owner)
                continue
        except Exception:
            logger.exception("Worker loop error")
        await asyncio.sleep(IDLE_SECONDS)
