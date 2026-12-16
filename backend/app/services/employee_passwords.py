from datetime import datetime, timezone
from secrets import token_urlsafe
from typing import Annotated

from fastapi import HTTPException
from pydantic import AfterValidator, Field, SecretStr

from app.utils.hash import hash_password


def validate_password(value: SecretStr) -> SecretStr:
    plain = value.get_secret_value()
    if len(plain.strip()) < 15 or plain != plain.strip():
        raise ValueError("Use at least 15 characters with no surrounding whitespace")
    return value


Password = Annotated[SecretStr, Field(max_length=128), AfterValidator(validate_password)]


def now_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def set_password(user, password, *, temporary):
    user.hashed_password = hash_password(password)
    user.must_change_password = temporary
    user.credential_version = (user.credential_version or 0) + 1


def temporary_password(user, supplied=None):
    password = supplied.get_secret_value() if supplied else token_urlsafe(24)
    set_password(user, password, temporary=True)
    return password


def require_current_credentials(user, claims):
    if claims.get("credential_version", 0) != (user.credential_version or 0):
        raise HTTPException(401, "Session expired. Sign in again.")
