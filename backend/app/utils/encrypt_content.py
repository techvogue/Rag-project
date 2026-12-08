import os
from base64 import urlsafe_b64encode

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi.concurrency import run_in_threadpool

from app.utils.derive_key import ITERATIONS, derive_key

VERSION = "v2:"


def is_current_format(encrypted: str) -> bool:
    return encrypted.startswith(VERSION)


async def encrypt_content(content: str, password: str) -> str:
    """AES-256-GCM. Format: "v2:" + base64(salt + nonce + ciphertext and tag)."""
    return await run_in_threadpool(_encrypt, content, password)


def _encrypt(content: str, password: str) -> str:
    salt, nonce = os.urandom(16), os.urandom(12)
    key = derive_key(password, salt, ITERATIONS)
    ciphertext = AESGCM(key).encrypt(nonce, content.encode(), VERSION.encode())
    return VERSION + urlsafe_b64encode(salt + nonce + ciphertext).decode()
