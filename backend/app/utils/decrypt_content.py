from base64 import urlsafe_b64decode

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi.concurrency import run_in_threadpool

from app.utils.derive_key import ITERATIONS, LEGACY_ITERATIONS, derive_key
from app.utils.encrypt_content import VERSION, is_current_format


async def decrypt_content(encrypted_data: str, password: str) -> str:
    """Raises ValueError if the password is wrong or the data was changed."""
    decrypt = _decrypt if is_current_format(encrypted_data) else _decrypt_legacy
    try:
        return await run_in_threadpool(decrypt, encrypted_data, password)
    except Exception:
        raise ValueError("Incorrect password or corrupt data.") from None


def _decrypt(encrypted_data: str, password: str) -> str:
    data = urlsafe_b64decode(encrypted_data[len(VERSION):])
    salt, nonce, ciphertext = data[:16], data[16:28], data[28:]
    key = derive_key(password, salt, ITERATIONS)
    return AESGCM(key).decrypt(nonce, ciphertext, VERSION.encode()).decode("utf-8")


def _decrypt_legacy(encrypted_data: str, password: str) -> str:
    """Older AES-CFB data. It has no tamper check; unlocking re-encrypts it."""
    data = urlsafe_b64decode(encrypted_data + "=" * (-len(encrypted_data) % 4))
    salt, iv, ciphertext = data[:16], data[16:32], data[32:]
    key = derive_key(password, salt, LEGACY_ITERATIONS)
    decryptor = Cipher(algorithms.AES(key), modes.CFB(iv)).decryptor()
    return (decryptor.update(ciphertext) + decryptor.finalize()).decode("utf-8")
