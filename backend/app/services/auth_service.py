import logging
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool

from app.config import RESET_LINK_MINUTES, VERIFY_LINK_HOURS
from app.database.user_db import create_user, get_user_by_email, set_password_hash, update_user
from app.models.user_model import User
from app.schemas.auth_schema import UserLoginRequest, UserResponse, UserSignupRequest
from app.services.account_token_service import (
    RESET_PASSWORD,
    VERIFY_EMAIL,
    create_token,
    delete_tokens,
    use_token,
)
from app.services.email_service import link, send_email
from app.utils.hash_password import hash_password
from app.utils.verify_password import needs_rehash, verify_password

logger = logging.getLogger(__name__)

INVALID_LINK = "This link is invalid or has expired. Please request a new one."

# Verified when the account doesn't exist, so both cases take the same time
_DUMMY_HASH = hash_password("not-a-real-password")


def to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=str(user.id), name=user.name, email=user.email,
        created_at=user.created_at, email_verified=user.email_verified,
    )


async def signup(data: UserSignupRequest) -> User:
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
            "email_verified": False,
            "session_version": 0,
        })
    if not user:
        raise HTTPException(status_code=400, detail="User already exists")
    return user


async def login(data: UserLoginRequest) -> User:
    user = await get_user_by_email(data.email.lower())
    stored = user.password if user else _DUMMY_HASH
    valid = await run_in_threadpool(verify_password, data.password, stored)
    if not user or not valid:
        raise HTTPException(status_code=400, detail="Invalid email or password")

    if needs_rehash(stored):
        await set_password_hash(user.id, await run_in_threadpool(hash_password, data.password))
    return user


# 🔹 Email verification
async def send_verification_email(user: User) -> None:
    """Runs after the response. Never raises."""
    try:
        token = await create_token(user.id, VERIFY_EMAIL, timedelta(hours=VERIFY_LINK_HOURS))
        await send_email(user.email, "Confirm your InsightFlow email address", (
            f"Hi {user.name},\n\n"
            f"Please confirm your email address to start uploading documents:\n"
            f"{link('/verify-email', token)}\n\n"
            f"The link works for {VERIFY_LINK_HOURS} hours. "
            f"If you did not sign up for InsightFlow, you can ignore this email."
        ))
    except Exception:
        logger.exception("Could not send the verification email")


async def verify_email(token: str) -> None:
    user_id = await use_token(token, VERIFY_EMAIL)
    if not user_id:
        raise HTTPException(status_code=400, detail=INVALID_LINK)
    await update_user(user_id, {"$set": {"email_verified": True}})


# 🔹 Password reset
async def send_password_reset(email: str) -> None:
    """Runs after the response, so the reply takes the same time whether or not the
    account exists. Never raises."""
    try:
        user = await get_user_by_email(email.lower())
        if not user:
            return
        token = await create_token(user.id, RESET_PASSWORD, timedelta(minutes=RESET_LINK_MINUTES))
        await send_email(user.email, "Reset your InsightFlow password", (
            f"Hi {user.name},\n\n"
            f"Someone (hopefully you) asked to reset your InsightFlow password. "
            f"Choose a new one here:\n"
            f"{link('/reset-password', token)}\n\n"
            f"The link works once, for {RESET_LINK_MINUTES} minutes. "
            f"If you did not ask for this, ignore this email; your password stays the same.\n\n"
            f"Passwords of confidential documents are separate and cannot be reset."
        ))
    except Exception:
        logger.exception("Could not send the password reset email")


async def reset_password(token: str, new_password: str) -> None:
    user_id = await use_token(token, RESET_PASSWORD)
    if not user_id:
        raise HTTPException(status_code=400, detail=INVALID_LINK)
    hashed = await run_in_threadpool(hash_password, new_password)
    # Raising session_version logs out every session; the email link proves the address
    await update_user(user_id, {
        "$set": {"password": hashed, "email_verified": True},
        "$inc": {"session_version": 1},
    })
    await delete_tokens(user_id, RESET_PASSWORD)
