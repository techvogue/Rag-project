import base64
import hashlib
import os

from cryptography.fernet import Fernet


def server_fernet(purpose: str) -> Fernet:
    """Authenticated encryption with a key derived from JWT_SECRET, separate per purpose."""
    secret = os.getenv("JWT_SECRET")
    if not secret:
        raise RuntimeError("JWT_SECRET is not set.")
    digest = hashlib.sha256(f"{purpose}:{secret}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))
