from datetime import datetime, timezone

from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool

from app.database.user_db import create_user, get_user_by_email, set_password_hash
from app.models.user_model import User
from app.schemas.auth_schema import UserLoginRequest, UserResponse, UserSignupRequest
from app.utils.hash_password import hash_password
from app.utils.verify_password import needs_rehash, verify_password

# Verified when the account doesn't exist, so both cases take the same time
_DUMMY_HASH = hash_password("not-a-real-password")


def to_user_response(user: User) -> UserResponse:
    return UserResponse(id=str(user.id), name=user.name, email=user.email, created_at=user.created_at)


async def signup(data: UserSignupRequest) -> UserResponse:
    email = data.email.lower()
    hashed = await run_in_threadpool(hash_password, data.password)
    user = None
    if not await get_user_by_email(email):
        user = await create_user({
            "name": data.name,
            "email": email,
            "password": hashed,
            "created_at": datetime.now(timezone.utc),
            "documents": [],
            "total_qna": 0,
        })
    if not user:
        raise HTTPException(status_code=400, detail="User already exists")
    return to_user_response(user)


async def login(data: UserLoginRequest) -> UserResponse:
    user = await get_user_by_email(data.email.lower())
    stored = user.password if user else _DUMMY_HASH
    valid = await run_in_threadpool(verify_password, data.password, stored)
    if not user or not valid:
        raise HTTPException(status_code=400, detail="Invalid email or password")

    if needs_rehash(stored):
        await set_password_hash(user.id, await run_in_threadpool(hash_password, data.password))
    return to_user_response(user)
