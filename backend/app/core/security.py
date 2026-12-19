from __future__ import annotations

from cryptography.fernet import Fernet


def encrypt_secret(plaintext: str, encryption_key: str) -> bytes:
    """Encrypt sensitive credentials (e.g. OAuth tokens) at rest using Fernet."""
    if not encryption_key:
        raise ValueError("ENCRYPTION_KEY must be configured before encrypting secrets")
    fernet = Fernet(encryption_key.encode("utf-8"))
    return fernet.encrypt(plaintext.encode("utf-8"))


def decrypt_secret(ciphertext: bytes, encryption_key: str) -> str:
    """Decrypt sensitive credentials encrypted with encrypt_secret."""
    if not encryption_key:
        raise ValueError("ENCRYPTION_KEY must be configured before decrypting secrets")
    fernet = Fernet(encryption_key.encode("utf-8"))
    return fernet.decrypt(ciphertext).decode("utf-8")
