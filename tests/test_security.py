from datetime import UTC, datetime, timedelta

import pytest
from jose import jwt

from app.core.config import get_settings
from app.core.security import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_hash_is_bcrypt_and_not_plain_text() -> None:
    hashed = hash_password("S3cret-pass")
    assert hashed != "S3cret-pass"
    assert hashed.startswith("$2")


def test_hash_is_salted() -> None:
    assert hash_password("same") != hash_password("same")


def test_verify_password() -> None:
    hashed = hash_password("S3cret-pass")
    assert verify_password("S3cret-pass", hashed) is True
    assert verify_password("wrong", hashed) is False


def test_token_roundtrip_has_expected_claims() -> None:
    token = create_access_token(42, "agent")
    claims = decode_access_token(token)
    assert claims["sub"] == "42"
    assert claims["role"] == "agent"
    assert claims["typ"] == "staff"
    assert claims["exp"] > claims["iat"]


def test_expired_token_is_rejected() -> None:
    token = create_access_token(1, "agent", expires_minutes=-1)
    with pytest.raises(InvalidTokenError):
        decode_access_token(token)


def test_tampered_token_is_rejected() -> None:
    token = create_access_token(1, "agent")
    with pytest.raises(InvalidTokenError):
        decode_access_token(token[:-2] + "xx")


def test_token_signed_with_other_secret_is_rejected() -> None:
    settings = get_settings()
    forged = jwt.encode(
        {
            "sub": "1",
            "role": "supervisor",
            "typ": "staff",
            "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
        },
        "another-secret",
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(forged)


def test_token_without_role_is_rejected() -> None:
    settings = get_settings()
    token = jwt.encode(
        {
            "sub": "1",
            "typ": "staff",
            "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(token)


@pytest.mark.parametrize("typ", [None, "ticket", "STAFF", ""])
def test_token_without_staff_typ_is_rejected(typ: str | None) -> None:
    settings = get_settings()
    claims = {
        "sub": "1",
        "role": "agent",
        "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
    }
    if typ is not None:
        claims["typ"] = typ
    token = jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    with pytest.raises(InvalidTokenError, match="not a staff token"):
        decode_access_token(token)


def test_missing_secret_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "jwt_secret", "")
    with pytest.raises(RuntimeError):
        create_access_token(1, "agent")
