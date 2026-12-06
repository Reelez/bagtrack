"""ADR-0006: claim state machine as a table of cases."""

import pytest

from app.models.enums import ClaimStatus
from app.services.claim_state import can_transition, requires_comment

ALLOWED = {
    ("abierto", "en_revision"),
    ("abierto", "resuelto"),
    ("abierto", "rechazado"),
    ("en_revision", "resuelto"),
    ("en_revision", "rechazado"),
}
ALL = [status.value for status in ClaimStatus]


@pytest.mark.parametrize("current", ALL)
@pytest.mark.parametrize("target", ALL)
def test_transition_table(current: str, target: str) -> None:
    assert can_transition(current, target) is ((current, target) in ALLOWED)


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        ("abierto", False),
        ("en_revision", False),
        ("resuelto", True),
        ("rechazado", True),
    ],
)
def test_requires_comment_only_for_final_states(target: str, expected: bool) -> None:
    assert requires_comment(target) is expected
