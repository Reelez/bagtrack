"""Tests for SMTP-related settings."""

from app.core.config import Settings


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
