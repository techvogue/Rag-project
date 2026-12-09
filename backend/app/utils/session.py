import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Response

from app.config import COOKIE_SAMESITE, COOKIE_SECURE, JWT_SECRET, SESSION_HOURS
from app.database.db import get_db

ALGORITHM = "HS256"
DEVICE_DAYS = 180
# __Host- cookies can't be set by a subdomain, but browsers require Secure for them
_PREFIX = "__Host-" if COOKIE_SECURE else ""
SESSION_COOKIE = f"{_PREFIX}session"
DEVICE_COOKIE = f"{_PREFIX}device"


def _encode(kind: str, subject: str, lifetime: timedelta, **extra) -> str:
    now = datetime.now(timezone.utc)
    claims = {"typ": kind, "sub": subject, "jti": uuid.uuid4().hex, "iat": now, "exp": now + lifetime, **extra}
    return jwt.encode(claims, JWT_SECRET, algorithm=ALGORITHM)


def _decode(kind: str, token: Optional[str]) -> Optional[dict]:
    if not token:
        return None
    try:
        claims = jwt.decode(
            token, JWT_SECRET, algorithms=[ALGORITHM], options={"require": ["exp", "sub", "jti", "typ"]}
        )
    except jwt.InvalidTokenError:
        return None
    return claims if claims["typ"] == kind else None


def _set(response: Response, name: str, value: str, lifetime: timedelta) -> None:
    response.set_cookie(
        name, value, max_age=int(lifetime.total_seconds()), path="/",
        httponly=True, secure=COOKIE_SECURE, samesite=COOKIE_SAMESITE,
    )


def _email_hash(email: str) -> str:
    return hashlib.sha256(email.lower().encode()).hexdigest()


def start_session(response: Response, user_id: str, email: str, session_version: int = 0) -> None:
    session = timedelta(hours=SESSION_HOURS)
    device = timedelta(days=DEVICE_DAYS)
    # "sv" ties the session to the password: a reset raises the user's version
    _set(response, SESSION_COOKIE, _encode("session", str(user_id), session, sv=session_version), session)
    _set(response, DEVICE_COOKIE, _encode("device", _email_hash(email), device), device)


def clear_session(response: Response) -> None:
    response.delete_cookie(
        SESSION_COOKIE, path="/", httponly=True, secure=COOKIE_SECURE, samesite=COOKIE_SAMESITE
    )


def read_session(token: Optional[str]) -> Optional[dict]:
    return _decode("session", token)


def known_device(token: Optional[str], email: str) -> Optional[str]:
    """Returns the device ID if this browser has logged in to this account before."""
    claims = _decode("device", token)
    return claims["jti"] if claims and claims["sub"] == _email_hash(email) else None


async def revoke_session(claims: dict) -> None:
    expires = datetime.fromtimestamp(claims["exp"], timezone.utc)
    await (await get_db())["revoked_sessions"].update_one(
        {"_id": claims["jti"]}, {"$set": {"expires_at": expires}}, upsert=True
    )


async def is_revoked(claims: dict) -> bool:
    return await (await get_db())["revoked_sessions"].find_one({"_id": claims["jti"]}) is not None
