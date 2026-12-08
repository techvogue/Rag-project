from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

LEGACY_ITERATIONS = 100_000
ITERATIONS = 600_000


def derive_key(password: str, salt: bytes, iterations: int) -> bytes:
    """Derives a 256-bit key from the password using PBKDF2 with SHA-256."""
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=iterations)
    return kdf.derive(password.encode())
