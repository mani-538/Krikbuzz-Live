"""Password hashing (Argon2id) and JWT token utilities."""

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
import jwt

from .config import Settings


class InvalidTokenError(Exception):
    """Raised when a JWT access token is missing, malformed, or expired."""


def _build_hasher(settings: Settings) -> PasswordHasher:
    """Create an Argon2id PasswordHasher from application settings."""
    return PasswordHasher(
        time_cost=settings.argon2_time_cost,
        memory_cost=settings.argon2_memory_cost,
        parallelism=settings.argon2_parallelism,
        type=Type.ID,
    )


def hash_password(password: str, settings: Settings) -> str:
    """Hash a plaintext password using Argon2id."""
    return _build_hasher(settings).hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash."""
    try:
        return PasswordHasher().verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def _require_jwt_secret(settings: Settings) -> str:
    """Return configured JWT signing secret or fail loudly."""
    if not settings.jwt_secret_key:
        raise RuntimeError("JWT_SECRET_KEY is not configured")
    return settings.jwt_secret_key


def create_access_token(user_id: uuid.UUID, role: str, settings: Settings) -> str:
    """Create a signed JWT access token for an authenticated user."""
    secret = _require_jwt_secret(settings)
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Decode and validate a JWT access token's signature and expiration."""
    secret = _require_jwt_secret(settings)
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("Invalid or expired token") from exc

    if not isinstance(payload.get("sub"), str) or not payload["sub"]:
        raise InvalidTokenError("Invalid token subject")
    return payload
