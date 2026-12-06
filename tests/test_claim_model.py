"""BR-08: overdue calculation on the Claim model."""

from datetime import UTC, datetime, timedelta

import pytest

from app.models import Claim

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


def _claim(status: str, age_hours: float, naive: bool = False) -> Claim:
    created = NOW - timedelta(hours=age_hours)
    return Claim(
        status=status, created_at=created.replace(tzinfo=None) if naive else created
    )


@pytest.mark.parametrize(
    ("status", "age_hours", "expected"),
    [
        ("abierto", 49, True),
        ("en_revision", 72, True),
        ("abierto", 48, False),
        ("abierto", 1, False),
        ("resuelto", 100, False),
        ("rechazado", 100, False),
    ],
)
def test_is_overdue_at(status: str, age_hours: float, expected: bool) -> None:
    assert _claim(status, age_hours).is_overdue_at(NOW) is expected


def test_is_overdue_at_treats_naive_datetimes_as_utc() -> None:
    assert _claim("abierto", 49, naive=True).is_overdue_at(NOW) is True
