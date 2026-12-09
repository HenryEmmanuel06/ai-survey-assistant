"""Fernet encryption for research session credentials.

Only ciphertext is persisted to `research_accounts.credentials_encrypted`.
Decrypted material is only materialized inside the worker process when needed
and is never returned to the frontend.
"""
from __future__ import annotations

import base64
import hashlib
import json

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings
from app.core.errors import EncryptionError


def _fernet() -> Fernet:
    key = get_settings().session_encryption_key.strip()
    if not key:
        raise EncryptionError(
            "SESSION_ENCRYPTION_KEY is not configured; research credentials cannot be stored")
    try:
        # Accept a proper 32-byte urlsafe-base64 Fernet key directly; otherwise
        # deterministically derive one from the passphrase.
        Fernet(key.encode())
        fkey = key.encode()
    except (ValueError, InvalidToken):
        fkey = base64.urlsafe_b64encode(hashlib.sha256(key.encode()).digest())
    return Fernet(fkey)


def encrypt_credentials(payload: dict) -> str:
    """Encrypt a credentials JSON document; returns ciphertext string."""
    return _fernet().encrypt(json.dumps(payload).encode()).decode()


def decrypt_credentials(ciphertext: str) -> dict:
    """Decrypt previously stored ciphertext. Raises AppError on tamper."""
    try:
        return json.loads(_fernet().decrypt(ciphertext.encode()).decode())
    except InvalidToken as exc:
        raise EncryptionError(
            "Stored research credentials cannot be decrypted") from exc


def generate_key() -> str:
    """Helper: generate a fresh Fernet key for SESSION_ENCRYPTION_KEY."""
    return Fernet.generate_key().decode()
