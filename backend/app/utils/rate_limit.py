import hashlib
import time
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.config import TRUSTED_PROXY_COUNT
from app.database.db import get_db

MINUTE, HOUR, DAY = 60, 3600, 86400


def client_ip(request: Request) -> str:
    """
    X-Forwarded-For can be forged, so only entries added by our own
    TRUSTED_PROXY_COUNT proxies are believed, counted from the right.
    """
    if TRUSTED_PROXY_COUNT > 0:
        header = ",".join(request.headers.getlist("x-forwarded-for"))
        hops = [h.strip() for h in header.split(",") if h.strip()]
        if len(hops) >= TRUSTED_PROXY_COUNT:
            return hops[-TRUSTED_PROXY_COUNT]
    return request.client.host if request.client else "unknown"


async def enforce_rate_limit(scope: str, key, limit: int, window_seconds: int) -> None:
    """Fixed-window counter in MongoDB, so limits hold across server instances."""
    now = int(time.time())
    window = now // window_seconds
    key_hash = hashlib.sha256(str(key).encode()).hexdigest()
    doc_id = f"{scope}:{window_seconds}:{window}:{key_hash}"
    collection = (await get_db())["rate_limits"]
    update = {
        "$inc": {"count": 1},
        "$setOnInsert": {"expires_at": datetime.now(timezone.utc) + timedelta(seconds=window_seconds)},
    }

    for attempt in range(2):
        try:
            entry = await collection.find_one_and_update(
                {"_id": doc_id}, update, upsert=True, return_document=ReturnDocument.AFTER
            )
            break
        except DuplicateKeyError:  # two first requests raced on the insert
            if attempt == 1:
                raise

    if entry["count"] > limit:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please try again later.",
            headers={"Retry-After": str((window + 1) * window_seconds - now)},
        )
