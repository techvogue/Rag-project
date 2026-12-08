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
    if not user:
        raise HTTPException(status_code=401, detail="Please log in.")
    return user
