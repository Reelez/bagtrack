"""BR-02 and BR-03: pure state machine tests."""

import itertools

import pytest

from app.models.enums import BagStatus
from app.services.bag_state import BAG_TRANSITIONS, can_transition

ALLOWED = {
    ("registrado", "en_transito"),
    ("en_transito", "llegado"),
    ("en_transito", "retrasado"),
    ("en_transito", "extraviado"),
    ("retrasado", "llegado"),
    ("retrasado", "extraviado"),
    ("llegado", "entregado"),
    ("extraviado", "llegado"),
}


@pytest.mark.parametrize(
    ("current", "target"), list(itertools.product(BagStatus, BagStatus))
)
def test_transition_matrix_matches_br03(current: BagStatus, target: BagStatus) -> None:
    expected = (current.value, target.value) in ALLOWED
    assert can_transition(current, target) is expected
    assert can_transition(current.value, target.value) is expected


def test_entregado_is_final_and_every_status_is_mapped() -> None:
    assert BAG_TRANSITIONS[BagStatus.ENTREGADO] == frozenset()
    assert set(BAG_TRANSITIONS) == set(BagStatus)


def test_repeating_the_same_status_is_never_allowed() -> None:
    assert not any(can_transition(status, status) for status in BagStatus)
