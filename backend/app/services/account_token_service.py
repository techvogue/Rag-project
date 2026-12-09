"""One-time tokens for email links (verify email, reset password).

Only a hash of each token is stored, so a database leak cannot be used to reset
passwords. A token works once and expires; MongoDB deletes expired ones.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.database.db import get_db

COLLECTION = "account_tokens"
VERIFY_EMAIL = "verify-email"
RESET_PASSWORD = "reset-password"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def create_token(user_id: str, purpose: str, lifetime: timedelta) -> str:
    """Replaces any earlier token of the same purpose, so only the newest link works."""
    await delete_tokens(user_id, purpose)
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    await (await get_db())[COLLECTION].insert_one({
        "_id": _hash(token),
        "user_id": str(user_id),
        "purpose": purpose,
        "created_at": now,
        "expires_at": now + lifetime,
    })
    return token


async def use_token(token: str, purpose: str) -> Optional[str]:
    """Returns the user ID and deletes the token, or None if it is unknown, used or expired."""
    if not token or len(token) > 200:
        return None
    entry = await (await get_db())[COLLECTION].find_one_and_delete({
        "_id": _hash(token),
        "purpose": purpose,
        "expires_at": {"$gt": datetime.now(timezone.utc)},
    })
    return entry["user_id"] if entry else None


async def delete_tokens(user_id: str, purpose: Optional[str] = None) -> None:
    query = {"user_id": str(user_id)}
    if purpose:
        query["purpose"] = purpose
    await (await get_db())[COLLECTION].delete_many(query)
