"""Password hashing and JWT access tokens.

Security-sensitive module: read DEVELOPMENT_NOTES.md (Authentication) before
changing anything here.
"""

from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

# Argon2id: a slow, salted, memory-hard hash recommended for passwords.
_password_hash = PasswordHash.recommended()

# Used to spend the same time when an email does not exist, so response
# timing does not reveal which emails are registered.
_DUMMY_HASH = _password_hash.hash("dummy-password-for-timing")

ROLES = ("student", "recommender")


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        _password_hash.verify(password, _DUMMY_HASH)
        return False
    try:
        return _password_hash.verify(password, password_hash)
    except Exception:
        # Unusable hash (e.g. anonymized account): never authenticates.
        return False


def create_access_token(role: str, account_id: int) -> tuple[str, int]:
    """Return (token, lifetime_in_seconds).

    The subject encodes both the role and the id, because Student and
    Recommender ids come from two different tables and can collide.
    """
    lifetime = timedelta(minutes=settings.access_token_expire_minutes)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": f"{role}:{account_id}",
        "role": role,
        "iat": now,
        "exp": now + lifetime,
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, int(lifetime.total_seconds())


def decode_access_token(token: str) -> tuple[str, int] | None:
    """Return (role, account_id) for a valid token, or None.

    Expired, tampered or malformed tokens all return None.
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],  # never trust the token's own "alg"
            options={"require": ["exp", "sub", "role"]},
        )
        role, raw_id = payload["sub"].split(":", 1)
        if role not in ROLES or role != payload["role"]:
            return None
        return role, int(raw_id)
    except (jwt.PyJWTError, ValueError, KeyError, AttributeError):
        return None
