import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError

_hasher = PasswordHasher()


def verify_password(password: str, hashed_password: str) -> bool:
    if hashed_password.startswith("$2"):  # older bcrypt hashes, which only used 72 bytes
        return bcrypt.checkpw(password.encode("utf-8")[:72], hashed_password.encode("utf-8"))
    try:
        return _hasher.verify(hashed_password, password)
    except (Argon2Error, InvalidHashError):
        return False


def needs_rehash(hashed_password: str) -> bool:
    return hashed_password.startswith("$2") or _hasher.check_needs_rehash(hashed_password)
