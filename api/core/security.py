"""Passwords, tokens and encryption. Everything secret passes through here."""

import base64
import hashlib
import hmac
import secrets
import unicodedata
from functools import lru_cache
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from core.settings import settings

SHORTEST_PASSWORD, LONGEST_PASSWORD = 10, 200
KEY_VERSION = b"\x01"

# OWASP's advice for Argon2id. Small enough for many people to sign in at once.
_hasher = PasswordHasher(time_cost=2, memory_cost=19_456, parallelism=1)


@lru_cache
def _common() -> frozenset[str]:
    lines = Path(__file__).with_name("common_passwords.txt").read_text(encoding="utf-8")
    return frozenset(lines.split())


def weakness(password: str, email: str) -> str | None:
    """Why this password cannot be used, in plain words."""
    plain = unicodedata.normalize("NFKC", password).lower()
    if len(password) < SHORTEST_PASSWORD:
        return f"Use at least {SHORTEST_PASSWORD} characters."
    if plain in _common() or len(set(plain)) < 4:
        return "Many people use this password, so it is easy to guess. Choose another."
    if plain in (email, email.split("@")[0]):
        return "Do not use your email address as your password."
    return None


def hash_password(password: str) -> str:
    return _hasher.hash(unicodedata.normalize("NFKC", password))


@lru_cache
def _nobody() -> str:
    return _hasher.hash(secrets.token_urlsafe())


def password_matches(password: str, stored: str | None) -> bool:
    """Takes as long for an account that does not exist, so time reveals nothing."""
    try:
        _hasher.verify(stored or _nobody(), unicodedata.normalize("NFKC", password))
    except VerifyMismatchError:
        return False
    return stored is not None


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def fingerprint(text: str) -> str:
    """The same for the same text, but nobody can test guesses against it without our key."""
    return hmac.digest(_key(), b"fingerprint:" + text.encode(), "sha256").hex()


def token_for(text: str) -> str:
    """The same token for the same text, so that a lost answer can be given again."""
    return base64.urlsafe_b64encode(
        hmac.digest(_key(), b"token:" + text.encode(), "sha256")
    ).decode()


def signature(text: str) -> str:
    """Proves that BRAINS wrote this text. Never show one for text that somebody else chose."""
    return hmac.digest(_key(), b"signature:" + text.encode(), "sha256").hex()


def signed_by_us(text: str, given: str) -> bool:
    return hmac.compare_digest(signature(text), given)


def encrypt(plain: bytes, belongs_to: bytes) -> bytes:
    """`belongs_to` ties the value to its row, so it cannot be copied to another."""
    nonce = secrets.token_bytes(12)
    return KEY_VERSION + nonce + AESGCM(_key()).encrypt(nonce, plain, belongs_to)


def decrypt(value: bytes, belongs_to: bytes) -> bytes:
    if value[:1] != KEY_VERSION:
        raise ValueError("Unknown encryption key version")
    return AESGCM(_key()).decrypt(value[1:13], value[13:], belongs_to)


def _key() -> bytes:
    key = base64.b64decode(settings().encryption_key.get_secret_value())
    if len(key) != 32:
        raise ValueError("BRAINS_ENCRYPTION_KEY must be 32 bytes in base64")
    return key
