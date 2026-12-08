import json

from cryptography.fernet import InvalidToken
from fastapi import HTTPException

from app.utils.server_crypto import server_fernet

UNLOCK_TTL_SECONDS = 30 * 60


def create_unlock_token(user_id, document_id, password: str) -> str:
    """
    Encrypted, short-lived proof that the user unlocked this document.
    The password travels inside because the server does not store the decryption key.
    """
    payload = {"u": str(user_id), "d": str(document_id), "p": password}
    return server_fernet("unlock-token").encrypt(json.dumps(payload).encode()).decode()


def password_from_unlock_token(token, user_id, document_id) -> str:
    locked = HTTPException(status_code=403, detail="Document is locked. Enter its password to continue.")
    if not token:
        raise locked
    try:
        payload = json.loads(server_fernet("unlock-token").decrypt(token.encode(), ttl=UNLOCK_TTL_SECONDS))
    except (InvalidToken, ValueError):
        raise locked
    if payload.get("u") != str(user_id) or payload.get("d") != str(document_id):
        raise locked
    return payload["p"]
