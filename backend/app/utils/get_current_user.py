from fastapi import HTTPException, Request

from app.database.user_db import get_user_by_id
from app.models.user_model import User
from app.utils.session import is_revoked


async def get_current_user(request: Request) -> User:
    # AuthMiddleware has already verified the cookie's signature and expiry
    claims = getattr(request.state, "session", None)
    if not claims or await is_revoked(claims):
        raise HTTPException(status_code=401, detail="Please log in.")
    user = await get_user_by_id(claims["sub"])
    # A password reset ends every session started before it
    if not user or claims.get("sv", 0) != user.session_version:
        raise HTTPException(status_code=401, detail="Please log in.")
    return user


async def get_verified_user(request: Request) -> User:
    """For actions that cost money or could be abused, such as uploads."""
    user = await get_current_user(request)
    if not user.email_verified:
        raise HTTPException(status_code=403, detail="Please verify your email address first. Check your inbox for the link.")
    return user
