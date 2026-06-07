from __future__ import annotations

import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from hashlib import sha256

import jwt
from pwdlib import PasswordHash

from app.core.config import settings


password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def create_access_token(subject: str, *, session_id: str | None = None) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.access_token_expire_minutes)).timestamp()),
    }
    if session_id:
        payload["sid"] = session_id
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])


def generate_recharge_code() -> str:
    seed = f"{uuid.uuid4().hex}:{secrets.token_urlsafe(32)}"
    raw = hmac.new(
        settings.recharge_code_secret.encode("utf-8"),
        seed.encode("utf-8"),
        sha256,
    ).hexdigest()[:32].upper()
    return "-".join(raw[index : index + 4] for index in range(0, len(raw), 4))


def normalize_recharge_code(code: str) -> str:
    return "".join(char for char in code.upper() if char.isalnum())


def hash_recharge_code(code: str) -> str:
    normalized = normalize_recharge_code(code)
    return hmac.new(
        settings.recharge_code_secret.encode("utf-8"),
        normalized.encode("utf-8"),
        sha256,
    ).hexdigest()
