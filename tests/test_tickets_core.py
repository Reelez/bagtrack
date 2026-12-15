"""Ticket code and ID document helpers (ADR-0009): normalization and HMAC."""

import pytest

from app.core.config import get_settings
from app.core.tickets import (
    TICKET_CODE_ALPHABET,
    hash_cedula,
    mask_cedula,
    normalize_cedula,
    normalize_ticket_code,
)


@pytest.mark.parametrize(
    "raw",
    [
        "Q4K7MZ",
        "q4k7mz",
        "q4k-7mz",
        " Q4K 7MZ ",
        "Q4K\u20117MZ",
        "q-4-k-7-m-z",
        "Ｑ4K7MZ",
    ],
)
def test_ticket_code_normalization_is_tolerant(raw: str) -> None:
    assert normalize_ticket_code(raw) == "Q4K7MZ"


@pytest.mark.parametrize(
    "raw",
    ["", "Q4K7M", "Q4K7MZZ", "Q4K7M0", "Q4K7MO", "Q4K7M1", "Q4K7MI", "Q4K7M!", "-----"],
)
def test_ticket_code_rejects_malformed_values(raw: str) -> None:
    with pytest.raises(ValueError, match="ticket_code"):
        normalize_ticket_code(raw)


def test_alphabet_has_32_symbols_without_look_alikes() -> None:
    assert len(TICKET_CODE_ALPHABET) == 32
    assert set("01OI").isdisjoint(TICKET_CODE_ALPHABET)
    for symbol in TICKET_CODE_ALPHABET:
        assert normalize_ticket_code(symbol * 6) == symbol * 6


@pytest.mark.parametrize(
    "raw",
    [
        "PA-123-4567",
        "pa 123 4567",
        "PA1234567",
        " pa-123 4567 ",
        "ＰＡ-１２３-４５６７",
    ],
)
def test_cedula_variants_are_equivalent(raw: str) -> None:
    assert normalize_cedula(raw) == "PA1234567"
    assert hash_cedula(raw) == hash_cedula("PA1234567")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("pb-234 5678", "PB2345678"),
        ("PC-3456789", "PC3456789"),
        ("n-12-3456", "N123456"),
        ("PA1234567", "PA1234567"),
        ("pa-123 4567", "PA1234567"),
    ],
)
def test_cedula_with_letters_is_accepted_and_upper_cased(
    raw: str, expected: str
) -> None:
    assert normalize_cedula(raw) == expected


@pytest.mark.parametrize(
    "raw", ["", "123", "8-12", "x" * 21, "8-123_4567", "8.123.4567"]
)
def test_cedula_rejects_malformed_values(raw: str) -> None:
    with pytest.raises(
        ValueError, match="ID document must have 4 to 20 letters or digits"
    ):
        normalize_cedula(raw)


def test_hash_is_hmac_sha256_hex_and_differs_per_document() -> None:
    digest = hash_cedula("PA1234567")
    assert len(digest) == 64
    assert set(digest) <= set("0123456789abcdef")
    assert digest != hash_cedula("PA1234568")
    assert "PA1234567" not in digest


def test_hash_depends_on_the_server_key(monkeypatch: pytest.MonkeyPatch) -> None:
    before = hash_cedula("PA1234567")
    monkeypatch.setattr(get_settings(), "id_hash_key", "another-key-" + "x" * 32)
    assert hash_cedula("PA1234567") != before


def test_hash_matches_a_reference_hmac() -> None:
    import hashlib
    import hmac

    key = get_settings().id_hash_key.encode()
    expected = hmac.new(key, b"PA1234567", hashlib.sha256).hexdigest()
    assert hash_cedula("PA1234567") == expected


@pytest.mark.parametrize(
    ("normalized", "expected"),
    [
        ("PM3000003", "*****0003"),
        ("PA1234567", "*****4567"),
        ("12345", "***45"),
        ("123456", "***456"),
        ("1234567", "****567"),
        ("12345678", "****5678"),
        ("1234", "****"),
        ("AB", "****"),
    ],
)
def test_mask_cedula_keeps_at_most_four_and_hides_at_least_half(
    normalized: str, expected: str
) -> None:
    assert mask_cedula(normalized) == expected


def test_mask_cedula_always_hides_at_least_half_of_the_characters() -> None:
    for length in range(4, 21):
        masked = mask_cedula(("A1" * 10)[:length])
        assert masked.count("*") >= length // 2


def test_mask_cedula_never_reveals_a_short_value() -> None:
    assert "1234" not in mask_cedula("1234")
