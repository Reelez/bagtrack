"""Bag status state machine (BR-02, BR-03)."""

from app.models.enums import BagStatus

# BR-03: allowed transitions. `entregado` is final (no outgoing transitions).
BAG_TRANSITIONS: dict[BagStatus, frozenset[BagStatus]] = {
    BagStatus.REGISTRADO: frozenset({BagStatus.EN_TRANSITO}),
    BagStatus.EN_TRANSITO: frozenset(
        {BagStatus.LLEGADO, BagStatus.RETRASADO, BagStatus.EXTRAVIADO}
    ),
    BagStatus.RETRASADO: frozenset({BagStatus.LLEGADO, BagStatus.EXTRAVIADO}),
    BagStatus.LLEGADO: frozenset({BagStatus.ENTREGADO}),
    BagStatus.EXTRAVIADO: frozenset({BagStatus.LLEGADO}),
    BagStatus.ENTREGADO: frozenset(),
}


def can_transition(current: BagStatus | str, target: BagStatus | str) -> bool:
    """Return True when BR-03 allows moving from `current` to `target`."""
    return BagStatus(target) in BAG_TRANSITIONS[BagStatus(current)]
