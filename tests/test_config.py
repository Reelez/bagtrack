"""Tests for SMTP-related settings."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

VALID_SECRET = "test-only-secret-0123456789-abcdefghijklmnop"
VALID_ID_KEY = "test-only-id-hash-key-0123456789-qrstuvwxyz"


@pytest.fixture(autouse=True)
def _valid_id_hash_key(monkeypatch):
    """Every test starts from a valid ID_HASH_KEY; some tests override it."""
    monkeypatch.setenv("ID_HASH_KEY", VALID_ID_KEY)


def test_smtp_defaults_target_local_mailhog(monkeypatch):
    for name in ("SMTP_HOST", "SMTP_PORT", "SMTP_FROM"):
        monkeypatch.delenv(name, raising=False)
    settings = Settings(_env_file=None)
    assert settings.smtp_host == "localhost"
    assert settings.smtp_port == 1025
    assert settings.smtp_from == "no-reply@bagtrack.local"


def test_smtp_settings_read_from_environment(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "mailhog")
    monkeypatch.setenv("SMTP_PORT", "2525")
    monkeypatch.setenv("SMTP_FROM", "ops@example.test")
    settings = Settings(_env_file=None)
    assert (settings.smtp_host, settings.smtp_port) == ("mailhog", 2525)
    assert settings.smtp_from == "ops@example.test"


def test_jwt_secret_accepts_a_long_secret(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", VALID_SECRET)
    assert Settings(_env_file=None).jwt_secret == VALID_SECRET


@pytest.mark.parametrize("secret", ["", "   ", "change-me", "CHANGE-ME", "changeme"])
def test_jwt_secret_rejects_missing_or_placeholder(monkeypatch, secret):
    monkeypatch.setenv("JWT_SECRET", secret)
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(_env_file=None)


def test_jwt_secret_rejects_unset_variable(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(_env_file=None)


def test_jwt_secret_rejects_short_secret(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "x" * 31)
    with pytest.raises(ValidationError, match="at least 32"):
        Settings(_env_file=None)


def test_jwt_secret_boundary_of_32_characters_is_valid(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "x" * 32)
    assert len(Settings(_env_file=None).jwt_secret) == 32


def test_jwt_secret_is_not_exposed_in_repr(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", VALID_SECRET)
    assert VALID_SECRET not in repr(Settings(_env_file=None))


def test_jwt_algorithm_defaults_to_hs256_and_rejects_others(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", VALID_SECRET)
    assert Settings(_env_file=None).jwt_algorithm == "HS256"
    monkeypatch.setenv("JWT_ALGORITHM", "none")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_id_hash_key_accepts_a_long_key(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", VALID_SECRET)
    monkeypatch.setenv("ID_HASH_KEY", VALID_ID_KEY)
    assert Settings(_env_file=None).id_hash_key == VALID_ID_KEY


@pytest.mark.parametrize("key", ["", "   ", "change-me", "CHANGE-ME", "changeme"])
def test_id_hash_key_rejects_missing_or_placeholder(monkeypatch, key):
    monkeypatch.setenv("JWT_SECRET", VALID_SECRET)
    monkeypatch.setenv("ID_HASH_KEY", key)
    with pytest.raises(ValidationError, match="ID_HASH_KEY"):
        Settings(_env_file=None)


def test_id_hash_key_rejects_unset_variable(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", VALID_SECRET)
    monkeypatch.delenv("ID_HASH_KEY", raising=False)
    with pytest.raises(ValidationError, match="ID_HASH_KEY"):
        Settings(_env_file=None)


def test_id_hash_key_rejects_short_key_and_accepts_the_boundary(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", VALID_SECRET)
    monkeypatch.setenv("ID_HASH_KEY", "k" * 31)
    with pytest.raises(ValidationError, match="at least 32"):
        Settings(_env_file=None)
    monkeypatch.setenv("ID_HASH_KEY", "k" * 32)
    assert len(Settings(_env_file=None).id_hash_key) == 32


def test_id_hash_key_must_differ_from_jwt_secret(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", VALID_SECRET)
    monkeypatch.setenv("ID_HASH_KEY", VALID_SECRET)
    with pytest.raises(ValidationError, match="different from JWT_SECRET"):
        Settings(_env_file=None)


def test_id_hash_key_is_not_exposed_in_repr(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", VALID_SECRET)
    monkeypatch.setenv("ID_HASH_KEY", VALID_ID_KEY)
    assert VALID_ID_KEY not in repr(Settings(_env_file=None))
