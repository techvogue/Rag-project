from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool

from app.config import (
    LOGIN_PER_IP_15MIN,
    LOGIN_PER_PAIR_15MIN,
    LOGIN_UNKNOWN_DEVICES_15MIN,
    SIGNUP_PER_IP_HOUR,
)
from app.models.user_model import User
from app.schemas.auth_schema import DeleteAccountRequest, UserLoginRequest, UserResponse, UserSignupRequest
from app.services.account_service import delete_account
from app.services.auth_service import login, signup, to_user_response
from app.utils.get_current_user import get_current_user
from app.utils.rate_limit import HOUR, MINUTE, client_ip, enforce_rate_limit
from app.utils.session import DEVICE_COOKIE, clear_session, known_device, revoke_session, start_session
from app.utils.verify_password import verify_password

router = APIRouter()


async def limit_login(request: Request, email: str) -> None:
    """
    Failed guesses elsewhere must not lock out the owner, so browsers that have logged
    in before get their own allowance, apart from the one that strangers share.
    """
    email, ip, window = email.lower(), client_ip(request), 15 * MINUTE
    device = known_device(request.cookies.get(DEVICE_COOKIE), email)
    if device:
        await enforce_rate_limit("login-device", device, LOGIN_PER_PAIR_15MIN, window)
        return
    await enforce_rate_limit("login-ip", ip, LOGIN_PER_IP_15MIN, window)
    await enforce_rate_limit("login-pair", f"{email}|{ip}", LOGIN_PER_PAIR_15MIN, window)
    await enforce_rate_limit("login-email", email, LOGIN_UNKNOWN_DEVICES_15MIN, window)


@router.post("/login")
async def login_user_route(data: UserLoginRequest, request: Request, response: Response):
    await limit_login(request, data.email)
    user = await login(data)
    start_session(response, user.id, user.email)
    return {"message": "Login successful", "user": user}


@router.post("/signup")
async def signup_user_route(data: UserSignupRequest, request: Request, response: Response):
    await enforce_rate_limit("signup-ip", client_ip(request), SIGNUP_PER_IP_HOUR, HOUR)
    user = await signup(data)
    start_session(response, user.id, user.email)
    return {"message": "Signup successful", "user": user}


@router.post("/logout")
async def logout_route(request: Request, response: Response):
    claims = getattr(request.state, "session", None)
    if claims:
        await revoke_session(claims)
    clear_session(response)
    return {"message": "Logged out"}


@router.get("/me", response_model=UserResponse)
async def me_route(current_user: User = Depends(get_current_user)):
    return to_user_response(current_user)


@router.delete("/me")
async def delete_account_route(
    data: DeleteAccountRequest,
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
):
    await enforce_rate_limit("delete-account", current_user.id, 5, 15 * MINUTE)
    if not await run_in_threadpool(verify_password, data.password, current_user.password):
        raise HTTPException(status_code=403, detail="Incorrect password.")
    await delete_account(current_user)
    await revoke_session(request.state.session)
    clear_session(response)
    return {"message": "Account deleted"}
