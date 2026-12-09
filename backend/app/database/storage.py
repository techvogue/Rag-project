from typing import Optional

from gridfs import AsyncGridFSBucket
from gridfs.errors import NoFile

from app.database.db import get_db

# GridFS keeps files in MongoDB, so they survive redeploys and are shared by all instances.


async def _bucket(name: str) -> AsyncGridFSBucket:
    return AsyncGridFSBucket(await get_db(), bucket_name=name)


async def file_exists(bucket: str, filename: str) -> bool:
    return await (await get_db())[f"{bucket}.files"].find_one({"filename": filename}) is not None


async def read_file(bucket: str, filename: str) -> Optional[bytes]:
    try:
        stream = await (await _bucket(bucket)).open_download_stream_by_name(filename)
        return await stream.read()
    except NoFile:
        return None


async def delete_file(bucket: str, filename: str, keep_id=None) -> None:
    fs = await _bucket(bucket)
    files = (await get_db())[f"{bucket}.files"]
    async for entry in files.find({"filename": filename}):
        if entry["_id"] != keep_id:
            try:
                await fs.delete(entry["_id"])
            except NoFile:
                pass


async def write_file(bucket: str, filename: str, data: bytes) -> None:
    """Writes the new version before removing older ones."""
    new_id = await (await _bucket(bucket)).upload_from_stream(filename, data)
    await delete_file(bucket, filename, keep_id=new_id)


async def file_version(bucket: str, filename: str):
    """Id of the newest version of a file, or None. Changes whenever the file is rewritten."""
    entry = await (await get_db())[f"{bucket}.files"].find_one(
        {"filename": filename}, {"_id": 1}, sort=[("uploadDate", -1), ("_id", -1)]
    )
    return entry["_id"] if entry else None
