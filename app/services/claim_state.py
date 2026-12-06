"""Claim status state machine (BR-07, ADR-0006)."""

from app.models.enums import CLOSED_CLAIM_STATUSES, ClaimStatus

# ADR-0006: `resuelto` and `rechazado` are final (no outgoing transitions).
CLAIM_TRANSITIONS: dict[ClaimStatus, frozenset[ClaimStatus]] = {
    ClaimStatus.ABIERTO: frozenset(
        {ClaimStatus.EN_REVISION, ClaimStatus.RESUELTO, ClaimStatus.RECHAZADO}
    ),
    ClaimStatus.EN_REVISION: frozenset({ClaimStatus.RESUELTO, ClaimStatus.RECHAZADO}),
    ClaimStatus.RESUELTO: frozenset(),
    ClaimStatus.RECHAZADO: frozenset(),
}


def can_transition(current: ClaimStatus | str, target: ClaimStatus | str) -> bool:
    """Return True when ADR-0006 allows moving from `current` to `target`."""
    return ClaimStatus(target) in CLAIM_TRANSITIONS[ClaimStatus(current)]


def requires_comment(target: ClaimStatus | str) -> bool:
    """BR-07: final states demand a non-empty comment."""
    return ClaimStatus(target) in CLOSED_CLAIM_STATUSES
