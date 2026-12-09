from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse

from app.config import FRONTEND_ORIGINS, MAX_BODY_MB
from app.utils.session import SESSION_COOKIE, read_session

PUBLIC_PATHS = {
    "/", "/livez", "/readyz", "/publichealth", "/api/login", "/api/signup", "/api/logout",
    # Email links open while logged out
    "/api/forgot-password", "/api/reset-password", "/api/verify-email",
}
DOCS_PATHS = {"/docs", "/openapi.json"}  # not registered in production
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
MAX_BODY_BYTES = MAX_BODY_MB * 1024 * 1024


class BodyTooLarge(Exception):
    pass


class AuthMiddleware:
    """Runs before the body is read: size limit, CSRF check, then the session cookie."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        connection = HTTPConnection(scope)
        headers = connection.headers
        path = scope["path"].rstrip("/") or "/"

        async def reject(status: int, detail: str):
            await JSONResponse({"detail": detail}, status_code=status)(scope, receive, send)

        length = headers.get("content-length", "0")
        if not length.isdigit() or int(length) > MAX_BODY_BYTES:
            return await reject(413, "Request is too large.")

        if scope["method"] not in SAFE_METHODS:
            # Other sites can't send this header without a CORS preflight, which only
            # our own origins pass
            if headers.get("x-requested-with") != "insightflow":
                return await reject(403, "Missing X-Requested-With header.")
            origin = headers.get("origin")
            if origin and origin not in FRONTEND_ORIGINS:
                return await reject(403, "Origin is not allowed.")

        claims = read_session(connection.cookies.get(SESSION_COOKIE))
        if claims:
            scope.setdefault("state", {})["session"] = claims
        elif path not in PUBLIC_PATHS | DOCS_PATHS and scope["method"] != "OPTIONS":
            return await reject(401, "Please log in.")

        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > MAX_BODY_BYTES:
                raise BodyTooLarge()
            return message

        try:
            await self.app(scope, limited_receive, send)
        except BodyTooLarge:
            await reject(413, "Request is too large.")
